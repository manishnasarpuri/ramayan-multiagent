# Ramayana Multimodal RAG: Design

First written 2026-12-24 · Manish

A second version of the Ramayana app, built from the first one (`ramayan-rag-system`), which stays as it is. New here: a hierarchical search, a team of agents with an orchestrator, questions with a picture or by voice, answers read aloud, and thoughtful answers.

**Status:** built and tried on one Mac. The answers have **not** been marked against the first app yet, so it is not known whether they are better.

## Why a second version

- The first app calls the language model three times for a new question: to split it, to choose chapters and to write. A paid model would make this expensive.
- It lists facts, but does not explain them.
- It understands only text, not pictures or speech.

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

**Commands:** `python -m ramayana_rag build` does everything except the notes, in about 3 minutes; it replaces the old index. `python -m ramayana_rag notes` writes the notes, in about 3½ hours. The numbers of cards and facts are made when the app starts for the first time, in about a minute. In this project the finished book was copied from the first app, and only the chapter cards and facts were made new.

## Is it agentic AI?

**A multimodal, multi-agent AI application: yes. Agentic AI in the strict sense: no.** In agentic AI, the language model itself decides what to do next, which tool to use and when it is finished. Here the orchestrator decides by rules written in code, and the language model only writes.

| | This app |
|---|---|
| Several agents with one job each | yes |
| Checks its own work, goes back and corrects it | yes, by rules |
| Uses tools: search, speech, pictures | yes, but the program chooses them |
| The language model plans and decides | **no** |

This is a decision, not an accident: one call of the language model for a new question keeps the cost low, and the same question always takes the same way, which can be tested. A language model that decides needs at least one more call for every decision.

**Neural models in use:** Gemma 4 12B (writing, pictures), Qwen3-Embedding (meaning), bge-reranker (order), Qwen3-TTS (reading with feeling), and the speech recognition and voice of the Mac.

## The orchestrator and its agents

![The orchestrator and its agents](diagrams/2-agents.svg)

| Agent | Job | Language model | Code |
|---|---|---|---|
| **Orchestrator** | decides who works next and what runs at the same time; sends the research agent back once when somebody is missing | no | `agents/orchestrator.py` |
| **Picture agent** | says what a picture shows and which scene it probably is; works only when there is a picture | 1 call | `agents/picture.py` |
| **Research agent** | divides two-sided questions by rules and finds the paragraphs | no | `agents/research.py` |
| **Coverage agent** | checks whether every name in the question appears in the paragraphs | no | `agents/coverage.py` |
| **Feeling agent** | marks up to 8 paragraphs in which the book itself shows grief, anger, love, joy, fear, regret or courage, so that the writer need not invent feelings | no | `agents/feeling.py` |
| **Wisdom agent** | marks up to 5 paragraphs in which the book itself teaches something in general words, such as "truth is verily the kingdom", so that the thoughts rest on the book | no | `agents/wisdom.py` |
| **Writer** | writes a thoughtful answer, or plain points; is told every side of the question | 1 call | `agents/writer.py` |
| **Checker** | removes invented sources and quotations, feelings for which the cited paragraph gives no sign, and parts without a source | no | `agents/checker.py` |
| **Critic** | finds out from the book who speaks, and corrects a quotation given to the wrong person; takes out a sentence that turns speaker and listener around | no | `agents/critic.py`, `retrieval/speakers.py` |

The agents do not talk to each other. Each leaves its result on a shared board (`agents/board.py`).

**Calls of the language model:** 1 for a new question, 2 with a picture, 2 for a follow-up such as "Why did he do that?", 0 for a repeated question. When the writer repeats itself, it writes a second time.

## What happens at the same time

![What happens at the same time](diagrams/4-together.svg)

- **The searches** for the sides of a question.
- **Coverage, Feeling and Wisdom** read the same paragraphs.
- **Writer, Checker, Critic and Speaker:** every finished part is checked, shown and read aloud while Gemma writes the next one. The speaker's start in the picture is an estimate.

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
| First app: 3 model calls, 6,000 words | 28 | 30 | 40 | **98** |
| Hierarchical: 1 model call, 8,000 words | 25 | 30 | 41 | **96** |
| Hierarchical with 6,000 words, without scenes | 22 to 25 | 27 | 39 to 40 | 89 to 91 |

The settings were chosen on these questions, so new questions may give a lower number. A search takes about 2.5 seconds, twice or three times that for two-sided questions. After this test, one rule was added for questions such as "when she had first been pleased". It applies to 2 of the 116 questions; one of them is now found completely, which makes 97, and the other is unchanged.

## Thoughtful answers

The usual way in this app; a switch in the sidebar gives plain facts instead. The writer answers in up to seven parts: short answer, what happens, what they feel, the hard choice, the deeper reason, what stays with us (one thing from the book, then a small scene from life today) and a question for the reader. It is asked to tell what people do, say and feel, and not what it stands for; one example in the instructions shows the difference, which helped more than a list of rules. The parts from the story need sources. "What stays with us" is marked on the page as an interpretation. A part is left out when the book tells nothing for it.

**The wisdom agent** knows a teaching by its wording ("he who ...", "a son must ...", "grief destroys ...") and finds 405 such paragraphs among 10,085. In a sample of 24, about 15 were real teachings, so its marks are only a hint for the writer.

**Checked by hand on 2026-12-24, two questions:** Kaikeyi's change of mind now has her first joy, Manthara's influence and the two boons, but two details are wrong: the nurse told Manthara, not Kaikeyi, and the quotation "Woe unto me" is spoken by Rama, not by the king. The answer on Sita and Lakshmana does not use the chapter in which Lakshmana asks to come along (Ayodhya 31), so it is incomplete.

**The critic, tested on 249 saved answers:** no wrong correction. It found both known mistakes of this kind: "Woe unto me" given to the king instead of Rama, and Rama's words to Lakshmana turned around. In a sample of 24 speakers recognised in the book, all were right. **Its limit:** the book names the speaker plainly for about 40% of its speeches (921 of 2,301), and for 10 of the 22 spoken quotations in the saved answers. It stays silent on the rest.

## Pictures and sound

- **Picture:** PNG or JPEG, with or without words. When nothing points to the Ramayana, the app says so and does not search. Tried with three drawings: the golden deer was recognised, two landscapes without figures were declined. Photos and paintings have not been tried.
- **Listen, the storyteller:** a finished answer is read with feeling by Qwen3-TTS 1.7B VoiceDesign (compressed, 2.3 GB) as a warm Indian woman. The word lists of the feeling agent decide how each part is read: grief slowly and with sorrow, love tenderly, the last thoughts like a dear friend. No call of Gemma is needed (`voice/storyteller.py`, `voice/speaking.py`).
  - The page starts it in the background (`voice/reading.py`) and looks in every 0.7 seconds for finished parts, so the page never has to wait.
  - It runs as a program of its own that starts with the click and ends after the last part, so its memory is free again. The first part plays after 5 to 10 seconds, while the next ones are being made.
  - **Memory, measured with everything loaded:** Gemma 9.0 GB, the engine with the search models 4.4 GB, the voice 4.0 GB at its peak; 17% of the memory of a 24 GB Mac stayed free. Without a limit on the memory it keeps, the voice alone took 12.3 GB.
  - **Limits:** only on Macs with an Apple chip. Names such as Kaikeyi may be said wrongly. Whether every part sounds like the same woman was not measured.
- **The voice of the Mac:** "Tara" (Indian English, female) reads while Gemma is still writing, and always when the voice model is missing; "Samantha" when Tara is not installed (`streamlit_app/speech.py`). On other computers nothing can be read aloud yet.
- **Speaking a question:** the microphone in the question box records, and the speech recognition of macOS 26 turns it into text, on the Mac itself and in Indian English (`voice/listen.swift`, `voice/listener.py`). Nothing is downloaded and no language model is used. A small helper program is compiled the first time, which takes a few seconds and needs Apple's command line tools.
- **Names:** the Mac does not know most names of the Ramayana. `voice/names.py` compares every word the book never uses with the names of the book, by sound: "Keiki" becomes Kaikeyi. The page shows "I heard this" before it asks, so that a wrong name costs no minute.
- **Test, 2026-12-24:** four questions full of names, each spoken by three Indian voices of the Mac: 8 of 12 could be asked as they were, 4 needed a correction (Mainaka twice, Kumbhakarna, and "dramas exile" for "Rama's exile"). About 0.2 seconds each. A real person's voice has not been tried.
- **Read answers aloud:** a switch that reads every new answer, so that a question can be asked and answered by voice.
- **Not used:** Gemma for sound. It lists the ability, but Ollama 0.40 did not pass a recording on in three ways that were tried.

## Known weaknesses

- **Comparison and theme questions** stay the weakest in the search.
- **The coverage agent only knows names.** It does not notice when a part without a name is missing.
- **Who does what:** Gemma sometimes gives an action to the wrong person. The critic only sees speech, and only when the book names the speaker plainly.
- **Time:** about a minute for a new question, as in the first app, because more text is read in the one call.

## Next

- [ ] Mark the answers strictly against the first app, on the 85 questions and on new ones.
- [ ] Try real paintings.
- [ ] Permission to use the translation, before anybody else gets the app.
