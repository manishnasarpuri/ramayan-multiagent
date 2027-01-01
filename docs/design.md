# Ramayana Multimodal RAG: Design

First written 2026-12-24 · Manish

An app that answers questions about the Valmiki Ramayana and names the place in the book for every fact. It has a hierarchical search, a team of agents with an orchestrator, questions with a picture or by voice, answers read aloud, and thoughtful answers.

**Status:** built and tried on one Mac. Its answers were marked on a sample of 24 questions (see Thoughtful answers), but not yet on all test questions.

## Goals

- **One call of the language model for a new question,** so that a paid model stays cheap. Splitting the question and choosing the chapters is done by code.
- **Explain, not only list:** first the facts, then the story behind them.
- **More than text:** questions with a picture or by voice.

## Ingestion: how the book is prepared

![Ingestion](diagrams/1-ingestion.svg)

This is the first step of all, and it runs once. Every later question uses its results.

| Step | What happens | Result | Code |
|---|---|---|---|
| Get the text | downloads Shastri's translation from archive.org, only if it is not there yet | one text file, 3.9 MB, about 600,000 words | `ingestion/downloader.py` |
| 1. Clean | takes out front matter, page headers and scanning noise | plain story text | `ingestion/shastri_cleaner.py` |
| 2. Split | finds the headings of books and chapters, even misread ones, and the blank lines between paragraphs | 7 books, 647 chapters with titles, 10,085 paragraphs | `ingestion/shastri_parser.py` |
| 3. Sections | joins whole paragraphs to pieces of about 200 words, a new one about every 120 words, so that no scene is cut in half; never across chapters | 3,227 sections, each headed by its book, chapter and title | `ingestion/section_chunker.py` |
| 4. Notes | Gemma writes 5 to 8 facts about every chapter, each with its paragraphs | 5,134 facts | `ingestion/note_writer.py` |
| 5. Store | keeps full chapters, word lists and numbers for the meaning | the files below | `indexing/builder.py`, `retrieval/hierarchical.py` |

**Turning text into numbers (embedding):** `Qwen/Qwen3-Embedding-0.6B` gives every text 1,024 numbers for its meaning.

| Level of the search | What gets numbers | How many | File in `data/` |
|---|---|---|---|
| 1. Chapters | a card for each chapter: title and all its notes | 647 | `index_sections/chapters.npz` |
| 2. Inside chapters | sections | 3,227 | `index_sections/vectors/` |
| 2. Inside chapters | single facts from the notes | 5,134 | `index_sections/facts.npz` |
| 3. Paragraphs | none; they are read as text | 10,085 | `index_sections/parents.json` |

Exact words are found with word lists (BM25) in `index_sections/keywords.pkl`; the notes as text are in `notes/notes.json`.

**Commands:** `python -m ramayana_rag build` does everything except the notes, in about 3 minutes. The new index is built beside the old one and takes its place only when it is complete, so a failed build changes nothing. `python -m ramayana_rag notes` writes the notes, in about 3½ hours. The numbers of cards and facts are made when the app starts for the first time, in about a minute.

## Is it agentic AI?

**A multimodal, multi-agent AI application: yes. Agentic AI in the strict sense: no.** In agentic AI, the language model itself decides what to do next, which tool to use and when it is finished. Here the orchestrator decides by rules written in code, and the language model only writes.

| | This app |
|---|---|
| Several agents with one job each | yes |
| Checks its own work, goes back and corrects it | yes, by rules |
| Uses tools: search, speech, pictures | yes, but the program chooses them |
| The language model plans and decides | **no** |

This is a decision, not an accident: one call of the language model for a new question keeps the cost low, and the same question always takes the same way, which can be tested. A language model that decides needs at least one more call for every decision.

**Neural models in use:** Gemma 4 12B, or a model of OpenAI or Cloudflare after switching (writing, pictures), Qwen3-Embedding (meaning), bge-reranker (order), Qwen3-TTS (reading with feeling), and the speech recognition and voice of the Mac.

## The orchestrator and its agents

![The orchestrator and its agents](diagrams/2-agents.svg)

| Agent | Job | Language model | Code |
|---|---|---|---|
| **Orchestrator** | decides who works next and what runs at the same time; sends the research agent back once when somebody is missing | no | `agents/orchestrator.py` |
| **Picture agent** | says what a picture shows and which scene it probably is; works only when there is a picture | 1 call | `agents/picture.py` |
| **Research agent** | divides two-sided questions by rules and finds the paragraphs | no | `agents/research.py` |
| **Coverage agent** | checks whether every name in the question appears in the paragraphs; it knows from the book which words are names, so small letters are fine and "Describe" is no person | no | `agents/coverage.py`, `retrieval/book_names.py` |
| **Feeling agent** | marks up to 8 paragraphs in which the book itself shows grief, anger, love, joy, fear, regret or courage, so that the writer need not invent feelings | no | `agents/feeling.py` |
| **Wisdom agent** | marks up to 5 paragraphs in which the book itself teaches something in general words, such as "truth is verily the kingdom", so that the thoughts rest on the book | no | `agents/wisdom.py` |
| **Writer** | writes the facts and then a story made of them, or the facts alone; is told every side of the question | 1 call | `agents/writer.py` |
| **Checker** | removes invented sources and quotations, feelings for which the cited paragraph gives no sign, every line without a source, and sentences of the story that rest on no fact | no | `agents/checker.py` |
| **Translator** | works around all others: puts a question into English, and the finished answer into the language of the reader | none for English, otherwise 1 to 3 | `agents/translator.py`, `languages/` |
| **Critic** | finds out from the book who speaks, and corrects a quotation given to the wrong person; takes out a sentence that turns speaker and listener around | no | `agents/critic.py`, `retrieval/speakers.py` |

The agents do not talk to each other. Each leaves its result on a shared board (`agents/board.py`).

**Calls of the language model:** 1 for a new question, 2 with a picture, 2 for a follow-up such as "Why did he do that?", 0 for a repeated question. Another language needs one short call for the question and one for the answer, and one more when lines have to be repeated. When the writer repeats itself, it writes a second time. When it breaks off, the reader gets an error and not half an answer; when it reaches its greatest length, the finished lines stay and a note says that the end is missing.

## The switch between the local model, OpenAI and Cloudflare

The reader chooses at the top of the sidebar who writes. Every model call goes through one small part that passes it on to the chosen model, so the agents do not know the difference.

![Who writes the answers](diagrams/5-switch.svg)

| Part | Job | Code |
|---|---|---|
| **Switch** | remembers the choice, and moves only after a good connection test | `llm/model_choice.py` |
| **OpenAI client** | sends the request, reads the reply piece by piece, explains every refusal in plain words | `llm/openai_client.py` |
| **Cloudflare client** | the same way of sending, with another address, token and explanations; thinking is switched off to save the free amount | `llm/cloudflare_client.py` |
| **Local client** | the same for Gemma in Ollama | `llm/ollama_client.py` |

- **The test asks for one word** instead of only looking whether the server is there, because an empty account is noticed only by a real request. For the local model it is enough that Ollama runs and has the model.
- **Stop** hangs up at once, on all models and also while the model is still reading (`llm/stopping.py`). The engine sends a sign of life every half second, so that the page can notice the click. With Gemma reading a long text, the next question was answered 2.9 seconds after the click; before, it took 23.9.
- **No change in the middle of an answer:** the switch refuses while a question is being answered.
- **The engine decides, the page only shows it.** After a failed test the switch goes back by itself.
- **Every start begins with the local model,** so that nothing leaves the computer by accident.
- **No silent change to the other model:** when OpenAI or Cloudflare fails during an answer, the page says why and the reader decides.
- **The key** is read from `.env` for every request, sent only to `api.openai.com`, and never written to a report. OpenAI's own error texts are not shown, because they may repeat a part of it.
- **Cloudflare's token** goes only to `api.cloudflare.com`. The account ID is a part of the address, so anything that does not look like one is refused before something is sent.
- **Cloudflare has not been tried** with a real account: quality, speed and the real number of free questions are open.
- **The memory of answers** keeps the models apart.
- **First trial, 2026-12-25, `gpt-6-luna`, 11 fixed paragraphs, no search:** connection test 2.3 s; a thoughtful answer 6.4 s, first line after 3.4 s; a follow-up 5.0 s. Gemma needed 19.0 s for the facts alone. Three whole questions with search, asked on the page: 12.3, 12.0 and 10.6 seconds, against about a minute with Gemma; a picture question 17.5 seconds, against 80. **Not measured yet:** quality on the test questions, and the real cost. The chapter notes are always written by the local model.

## What happens at the same time

![What happens at the same time](diagrams/4-together.svg)

- **The searches** for the sides of a question.
- **Coverage, Feeling and Wisdom** read the same paragraphs.
- **Writer, Checker, Critic and Speaker:** every finished part is checked, shown and read aloud while the language model writes the next one. The speaker's start in the picture is an estimate.

**What it brings, measured:** parallel searches save almost nothing on this Mac, 7.09 instead of 7.14 seconds for three of them, because 99% of a search is the reranker, and all searches share one graphics chip. Smaller batches save about 6%. On a machine with several chips the same code would gain more. Reading aloud during the writing is the real gain: in a test the voice began while Gemma was still writing.

## The hierarchical search

![The hierarchical search](diagrams/3-levels.svg)

1. **Chapters:** every chapter has a card with its title and all its notes, turned into numbers by `Qwen/Qwen3-Embedding-0.6B`. About 40 chapters go on.
2. **Inside them:** sections of about 200 words and single facts. `BAAI/bge-reranker-v2-m3` reads the question with every candidate. A very good section or fact can still move its chapter up.
3. **Scene:** a chapter gives a fifth of its points to the chapters before and after it, because a scene often runs over several.
4. **Paragraphs:** up to 1,200 words of a chapter and 8,000 words in all.

**Test of the search alone, 2026-12-24:** how often is all the needed text among the paragraphs that would be read?

| | Main 42 | Second 31 | Third 43 | All 116 |
|---|---|---|---|---|
| **As built:** 8,000 words | 25 | 30 | 41 | **96** |
| With 6,000 words, without scenes | 22 to 25 | 27 | 39 to 40 | 89 to 91 |

The settings were chosen on these questions, so new questions may give a lower number. A search takes about 2.5 seconds, twice or three times that for two-sided questions. After this test, one rule was added for questions such as "when she had first been pleased". It applies to 2 of the 116 questions; one of them is now found completely, which makes 97, and the other is unchanged.

## Thoughtful answers

The usual way in this app; a switch in the sidebar gives the facts alone. The language model writes both in one call:

1. **The facts:** up to 4 numbered points (8 until 2027-01-01, which was too much to read), each with its source, asked for with exactly the same words as a plain list.
2. **The story, made of these facts:** "The story", "The deeper reason", "What stays with us" (a small scene from life today, marked on the page as an interpretation) and "A question for you".

**The checker enforces the order:** a sentence of the story is taken out when it rests only on paragraphs that no fact uses, because it may tell of another event. When the passages do not hold the answer, Gemma is stopped after saying so, and nothing else is shown.

**Why facts first.** Four forms of a thoughtful answer were compared on 24 test questions drawn at random: 20 with an answer in the book and 4 without. Marked strictly by one reader, not blind:

| | Complete, of 20 | With a wrong statement, of 20 | Said plainly "not in the book", of 4 |
|---|---|---|---|
| Told parts only, no list | 11 | 11 | 1 |
| Facts first, with instructions of their own | 12 | not counted for all | 4 |
| **Facts first, in the words of the plain list (chosen)** | **15** | **4** | **4** |
| Plain list alone | 17 | 4 | 4 |

The sample is small, and 12 of the 24 questions were known while the instructions were being written. The price: the story now stays close to the facts and sounds less free than before.

**The wisdom agent** knows a teaching by its wording ("he who ...", "a son must ...", "grief destroys ...") and finds 405 such paragraphs among 10,085. In a sample of 24, about 15 were real teachings, so its marks are only a hint for the writer.

**The critic, tested on 249 saved answers:** no wrong correction there. Later one was found: Rama's words about the golden deer were given to Agastya, because Rama repeats a speech of Agastya just before (Aranya 43). There are 313 such repeated speeches in the book. The critic now stays silent after one of them; in a comparison over all 10,085 paragraphs it became silent in 126 and names nobody new. It found both known mistakes of this kind: "Woe unto me" given to the king instead of Rama, and Rama's words to Lakshmana turned around. In a sample of 24 speakers recognised in the book, all were right. **Its limit:** the book names the speaker plainly for about 40% of its speeches (921 of 2,301), and for 10 of the 22 spoken quotations in the saved answers. It stays silent on the rest.

**Two faults repaired on 31 December 2026,** measured on 817 different saved lines that hold a quotation and a source:

| Fault | Before | Now |
|---|---|---|
| Checker: a source was replaced although it was right for another quotation of the same sentence | 32 sentences | 0; the second source is added beside it |
| Critic: a sentence was "corrected" although it named no wrong speaker, as in "She told Rama, ..." | 9 of 10 corrections | 0; the one that is left is right |

The checker also takes no source from another chapter for one or two quoted words, because a word such as "overjoyed" may describe somebody else there. The critic leaves out the person who is spoken to, and stays silent when only "he" or "she" speaks. So it may miss a wrong speaker in such a sentence. The number of invented quotations found is the same as before (112).

**After a review of the whole code, the same day,** all faults it found were repaired, nearly every one with a test of its own. In the answers and the setup: claims without a source were shown in plain lists; true sentences of the story were lost when a source was corrected; short sourced answers were taken for refusals; broken-off and shortened replies looked complete; request words were taken for names; names in small letters were not recognised; and a failed build, a bad download or a damaged file could stop the app. On the page and around it: Stop did not free the model; a large photo, a long question or a taken port gave a wrong or technical message; divider lines started a second try; empty chapter notes counted as done; a missing speech language was blamed on the recording; the engine answered under foreign names. Measured without a language model:

- **Places, 2027-01-01:** "... at Chitrakuta" drew the search to chapters about the mountain and away from the argument. A question that names a place where something happens is now searched with and without it. Of the 116 test questions with an answer, 5 name such a place: the share of needed paragraphs that are read rose from 83% to 90%, and none fell. With eight more questions made for this, three needed chapters were gained and one was lost. It takes up to 2 seconds longer. Questions without a place are searched as before.
- **Small letters:** of the 25 two-sided questions among the 138 test questions, 23 are now divided correctly when typed in small letters; before, none was.
- **796 saved answers through the old and the new checker:** 284 lines without a source are gone, mostly introductions such as "To answer this question"; no line with a source is gone from a plain list. In 20 thoughtful answers whose facts had bullets instead of numbers, the story now keeps to the facts, as it already did for numbered ones.

## Pictures and sound

- **Picture:** PNG or JPEG, with or without words. When nothing points to the Ramayana, the app says so and does not search. Tried with three drawings: the golden deer was recognised, two landscapes without figures were declined. Photos and paintings have not been tried.
- **Listen, the storyteller:** a finished answer is read with feeling by Qwen3-TTS 1.7B VoiceDesign (compressed, 2.3 GB) as a warm Indian woman. The word lists of the feeling agent decide how each part is read: grief slowly and with sorrow, love tenderly, the last thoughts like a dear friend. No call of Gemma is needed (`voice/storyteller.py`, `voice/speaking.py`).
  - The page starts it in the background (`voice/reading.py`) and looks in every 0.7 seconds for finished parts, so the page never has to wait.
  - It runs as a program of its own that starts with the click and ends after the last part, so its memory is free again. The first part plays after 5 to 10 seconds, while the next ones are being made.
  - **Memory, measured with everything loaded:** Gemma 9.0 GB, the engine with the search models 4.4 GB, the voice 4.0 GB at its peak; 17% of the memory of a 24 GB Mac stayed free. Without a limit on the memory it keeps, the voice alone took 12.3 GB.
  - **Limits:** only on Macs with an Apple chip. Names such as Kaikeyi may be said wrongly. Whether every part sounds like the same woman was not measured.
- **The voice of the Mac:** "Tara" (Indian English, female) reads while the answer is still being written, and always when the voice model is missing; "Samantha" when Tara is not installed (`streamlit_app/speech.py`). On other computers nothing can be read aloud yet.
- **Speaking a question:** the microphone in the question box records, and the speech recognition of macOS 26 turns it into text, on the Mac itself and in Indian English (`voice/listen.swift`, `voice/listener.py`). Nothing is downloaded and no language model is used. A small helper program is compiled the first time, which takes a few seconds and needs Apple's command line tools.
- **Names:** the Mac does not know most names of the Ramayana. `voice/names.py` compares every word the book never uses with the names of the book, by sound: "Keiki" becomes Kaikeyi. The page shows "I heard this" before it asks, so that a wrong name costs no minute.
- **Test, 2026-12-24:** four questions full of names, each spoken by three Indian voices of the Mac: 8 of 12 could be asked as they were, 4 needed a correction (Mainaka twice, Kumbhakarna, and "dramas exile" for "Rama's exile"). About 0.2 seconds each. A real person's voice has not been tried.
- **Read answers aloud:** a switch that reads every new answer, so that a question can be asked and answered by voice.
- **Not used:** Gemma for sound. It lists the ability, but Ollama 0.40 did not pass a recording on in three ways that were tried.

## Other languages

**English inside, thirteen languages outside.** The book, the search for exact words, and the rules of the checker and the critic are English. If the model wrote its answer in Hindi at once, no quotation and no speaker could be checked any more. So the question is put into English, everything works as before, and only the finished, checked answer is translated.

- **Which language:** the letters of the question decide, without a language model (`languages/known.py`). Languages with shared or Latin letters are chosen in the sidebar.
- **What the model does not see:** numbers of points, headings and sources are taken off first and put back afterwards. Headings have fixed translations.
- **A translation can make a right answer wrong.** In the first trial with Gemma, Tamil once had Ravana instead of Rama and four years instead of fourteen; other lines held Chinese signs, English words or names in Latin letters. So `languages/faults.py` checks every line without a language model: letters of another script, main names that are missing or were not there before, and numbers from ten on. The model gets the usual spelling of the names, and numbers as digits.
- **A line with a fault** is asked for once more, with the reason and a little chance. If it is wrong again, it stays in English and the page says so. When the model fails, the English answer remains.
- **Tried, 2026-12-31, with Gemma:** 13 questions in eight languages, one of them Hindi in Latin letters, came into English correctly; so did three in Marathi, Bengali and French with an earlier wording of the instruction. Five lines of one saved answer were translated into each of the 12 languages: 59 of 60 passed the check, one Tamil line stayed in English. Two whole questions in Hindi: 116 seconds for a thoughtful answer, 38 of them for the translation, and 69 for a short list, 12 of them for the translation.
- **Limits:** the check knows 34 names and cannot judge meaning or style. "Before the sandals" became "at his feet" in Hindi, Bengali and Malayalam, and nothing noticed it. Tamil had the most slips. No native speaker has read the translations, and OpenAI has not been tried for them.

## On the internet, and with many users

An internet mode (`RAG_HOSTED=1`) for hosts, built on 2027-01-01 and not used on a real host yet. **[Security](security.md)** compares it with both OWASP lists and holds all limits and tests. The main decisions:

- **Personal codes instead of one password,** so that one person can be removed, and limits count for each. A right code always opens, also while somebody is guessing, so nobody can lock others out.
- **One question at a time, in a line** (`resilience/line.py`), because there is one graphics chip. Eight at most: a refusal at once is better than waiting for a quarter of an hour.
- **Circuit breakers** (`resilience/breaker.py`) around both models and, on the page, around the engine.
- **A layer in front of the page** (`streamlit_app/shield.py`) for limits by address and security headers. Streamlit has no setting for them.
- **A host gets plain files only** (`pack`): no vector database, because ChromaDB and orjson had critical weaknesses without a repair on 2027-01-01, and no pickle file, because reading one can run a program. All 3,227 sections are the same.
- **The model's text is cleaned** (`reasoning/plain_words.py`). In a test a question made it write a script and a picture link behind every line, and the checker let them pass, because the sources were right.

## Known weaknesses

- **Comparison and theme questions** stay the weakest in the search.
- **The coverage agent only knows names.** It does not notice when a part without a name is missing.
- **Who does what:** Gemma sometimes gives an action to the wrong person. The critic only sees speech, and only when the book names the speaker plainly.
- **Time:** about a minute for a new question with the local model; most of it is reading and writing.

## Next

- [ ] Mark the answers strictly on all test questions, by somebody else or blind.
- [ ] A warmer story that still keeps to the facts.
- [ ] Try real paintings.
- [ ] Let native speakers read the translations.
- [ ] Permission to use the translation, before anybody else gets the app.
