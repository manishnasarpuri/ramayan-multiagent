# Ask the Ramayana: Multimodal

An app that answers questions about the Valmiki Ramayana from Hari Prasad Shastri's translation. It names the place in the book for every fact and runs completely on your own computer, unless you switch it to OpenAI or Cloudflare.

## Start here: guide and videos

| I want to ... | Open this |
|---|---|
| **use the app,** step by step with pictures | [User guide](docs/guide/how-to-use.pdf) (PDF, 14 pages) |
| **watch how to use it** | [Video: how to use the app](https://github.com/manishnasarpuri/ramayan-multiagent/raw/main/docs/guide/how-to-use.mp4) (about 3 minutes) |
| **see how the book is prepared** for searching | [Video 1: preparing the book](https://github.com/manishnasarpuri/ramayan-multiagent/raw/main/docs/guide/1-preparing-the-book.mp4) (about 4 minutes) |
| **see how a question becomes an answer** | [Video 2: from question to answer](https://github.com/manishnasarpuri/ramayan-multiagent/raw/main/docs/guide/2-from-question-to-answer.mp4) (about 5 minutes) |
| **read how it is built,** with test results and limits | [Design document](docs/design.md) |
| **see how it is protected,** and what happens with many users | [Security](docs/security.md): the OWASP lists, limits, circuit breakers and tests |
| **walk through the code,** function by function | [Code walkthrough](docs/code-walkthrough.md), with flow diagrams and links to the lines |

The videos have a voice and captions. GitHub cannot play files of this size in the browser, so a click **downloads** the video (18 to 28 MB); then open it on your computer. **No sound?** VS Code plays these videos without it; open them in QuickTime Player or another video program. After the setup below, you also find everything in the folder `docs/guide`.

## What it can do

- **Agents:** an orchestrator leads a team that searches, looks for gaps, feelings and teachings, writes, checks, corrects and speaks, partly at the same time
- **Hierarchical search:** from chapters to sections to paragraphs, without the language model
- **Thoughtful answers:** first the facts with their sources, then the story behind them with its feelings and reasons, close to our own life
- **Pictures:** ask which scene a picture shows
- **Voice:** speak a question, and have answers read aloud
- **Thirteen languages:** ask in Hindi, Marathi, Gujarati, Bengali, Punjabi, Telugu, Tamil, Kannada, Malayalam, French, German, Spanish or English, and read the answer in that language

![The orchestrator and its agents](docs/diagrams/2-agents.svg)

**What to expect.** An answer takes about a minute with the local model, and about 12 seconds with OpenAI. In a small test with the local model 15 of 20 answers were complete and 4 of 20 had a wrong statement, so check the sources when it matters. More in the [design](docs/design.md).

## Before you start

| You need | Details |
|---|---|
| **A Mac with an Apple chip** (M1 or newer) | Built and tested on an M5 Mac with macOS 26. Windows and Linux have not been tried. |
| **24 GB of memory** | That is what it was tested with. The app wants about 14 GB free when it starts. With 16 GB it has not been tried and may be very slow. |
| **About 15 GB of free disk space** | Models about 10.5 GB, Python packages about 2 GB, the text and its index about 100 MB. |
| **Internet, for the setup only** | About 12 GB is downloaded once. Afterwards the app works offline, except with OpenAI or Cloudflare. |
| **Python 3.11** | Other versions have not been tried. |
| **[Ollama](https://ollama.com)** | Runs the language model on your computer. Tested with version 0.40. |
| **Git** | To get the code. |

**Is something missing?** With [Homebrew](https://brew.sh) you can install the last three in the Terminal:

    brew install python@3.11 git ollama
    brew services start ollama

If you install Ollama from its website instead, open the Ollama app once so that it is running.

## Set it up

Do these steps once. Open the **Terminal** app (press Cmd+Space, type *Terminal*, press Return), copy one line at a time, paste it and press Return. Wait until a line is finished before the next one.

Steps 1 to 5 are mostly downloading, about 9 GB.

**1. Get the code**

    git clone https://github.com/manishnasarpuri/ramayan-multiagent.git
    cd ramayan-multiagent

**2. Install the Python packages**

    python3.11 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/pip install -e .

**3. Download the language model** (7.2 GB)

    ollama pull gemma4:12b-it-qat

**4. Download the book and make it searchable**

    .venv/bin/python -m ramayana_rag build

This also downloads the first search model (1.1 GB). Making the index takes a few minutes more.

**5. Check the setup**

    .venv/bin/python -m ramayana_rag doctor

Every line should say `OK`. If only `memory` fails, close other programs and try again.

You can use the app now. One more step makes the answers better:

**6. Write the chapter notes** (recommended, runs by itself for hours)

    .venv/bin/python -m ramayana_rag notes

The language model writes short notes about each of the 647 chapters. The search uses them on its upper level, so this version needs them.

- It took about 3½ hours on the test Mac. Keep a laptop plugged in and awake.
- You can stop with Ctrl+C and continue later with the same command. You can also use the app meanwhile, in a second Terminal window.
- When it is finished, stop the app and start it again. Until then the app works without the notes, and the Quick answer switch stays grey.

**7. Download the storyteller's voice** (optional, 2.3 GB, only for Macs with an Apple chip)

    .venv/bin/hf download mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-4bit --local-dir data/models/storyteller

Without it, the voice of the Mac reads the answers.

## Use it

**New here?** The [user guide](docs/guide/how-to-use.pdf) and the videos are listed [at the top of this page](#start-here-guide-and-videos).

In the Terminal, inside the project folder:

    .venv/bin/python -m ramayana_rag page

Then open **http://localhost:8503** in your browser. The first start takes longer, because the second search model (2.1 GB) is downloaded; later starts take about 15 seconds. To stop the app, press Ctrl+C in the Terminal.

The Terminal then explains what the app does with every question: how it was understood, what every agent did, which chapters were found and read, and how long each step took.

**With VS Code:** open the project folder and press Cmd+Shift+B. This starts the app in the VS Code terminal.

- **Who writes the answers**, at the top of the sidebar: *Local* (Gemma on your computer, the usual way), *OpenAI* ([how](#using-openai-instead-of-the-local-model)) or *Cloudflare* ([how](#using-cloudflare-for-free)).
- Type a question, or click one on the map or under a character.
- Use full names in the first question; small letters are fine. After that, "he", "she" and "that" are understood.
- **Limit to a book** in the sidebar searches only one of the seven books.
- "How I answered" under an answer shows how long each step took.
- **Your questions** in the sidebar lists everything you asked; click one to see its answer. **Back to the journey** above the chat leads to the start page.
- While an answer is being written the other buttons are locked. **Stop** gives it up at once, also while the model is still reading.
- **Thoughtful answer** is switched on at first: the facts, then the story made of them. "What stays with us" is an interpretation. Switch it off for the facts alone.
- **A picture:** click the plus sign in the question box, or drop a PNG or JPEG there. A large photo is made smaller on your computer first.
- **Speak:** click the microphone in the question box, speak, click the tick. Correct a name if needed, then click **Ask**. The browser asks once whether it may use the microphone. Needs macOS 26 with speech recognition for English; the Indian one knows the names best.
- **Listen** below an answer reads it aloud with feeling, by a storyteller's voice if step 7 was done, otherwise by the voice of the Mac; the switch **Read answers aloud** does it for every new answer.
- **Language of the answers** in the sidebar: *As in the question* answers a question in Indian letters in its own language; Devanagari counts as Hindi. Choose the language for Marathi, French, German, Spanish and for Hindi in Latin letters. The answer is written and checked in English first and then translated line by line, so it takes longer: 38 seconds more for a long answer with the local model, 12 for a short list. **The checked English text** below the answer shows what was translated. A line that could not be translated reliably stays in English. The book's own words, the buttons and the user guide are in English, and questions can be spoken only in English. *Listen* needs a voice of the Mac for the language; Hindi, Telugu, Tamil, Kannada, Bengali, French, German and Spanish were there on the test Mac.
- **Quick answer** in the sidebar reads the notes instead of the full text. Use it for the main story; for exact numbers and less known names, leave it off.
- Conversations are not saved. They are gone when you reload the page or stop the app.

## Using OpenAI instead of the local model

This is optional. OpenAI's model takes over the writing, the pictures, the follow-up questions and the translations; the search, the checks and the voice stay on your computer. A first trial worked and was much faster than the local model, but how good its answers are has not been measured.

1. Make an API key on [platform.openai.com](https://platform.openai.com) and add credit. A ChatGPT subscription does not include this.
2. Copy `.env.example` to `.env` in the project folder and write your key behind `OPENAI_API_KEY=`. Keep the file to yourself; it is never uploaded.
3. Click **OpenAI** at the top of the sidebar.

The app first asks OpenAI for one word. Only when the internet, the key, the model and the credit are all in order does the switch move; otherwise it stays where it was and says what is wrong. This test costs a small part of a cent. No restart is needed after you change the key.

- **What it costs:** about 0.2 cents for a question with `gpt-6-luna`, estimated from the prices of December 2026.
- **What is sent:** your question, a picture if you add one, earlier questions and answers for a follow-up, and the passages that were found.
- **After every start** the app is back on *Local*, so nothing is sent by accident.
- "How I answered" shows which model wrote an answer.

## Using Cloudflare for free

Also optional. Cloudflare runs Gemma 4 26B, a larger relative of the local Gemma, and gives every account a free amount each day. On its free plan it stops when the amount is used up and charges nothing. **Not tried with a real account yet**, so how good and how fast its answers are is not known.

1. Make a free account on [cloudflare.com](https://dash.cloudflare.com/sign-up). Stay on the free plan.
2. Open *Workers AI*, choose *Use REST API*, then *Create a Workers AI API Token*. The same page shows your account ID.
3. Write both into the file `.env`, behind `CLOUDFLARE_ACCOUNT_ID=` and `CLOUDFLARE_API_TOKEN=`. If you have no `.env` yet, copy `.env.example`.
4. Click **Cloudflare** at the top of the sidebar. The connection is tested first, as with OpenAI.

- **How much is free:** 10,000 units a day, by our estimate 40 to 55 full questions. It is renewed at 5:30 in the morning, Indian time.
- **What is sent:** the same as to OpenAI. By its own [statement](https://developers.cloudflare.com/workers-ai/platform/data-usage/) Cloudflare neither keeps it nor trains on it.

## If something goes wrong

| What you see | What to do |
|---|---|
| "The model server is not reachable" | Start Ollama: open its app, or run `brew services start ollama`. |
| The switch does not move to OpenAI or Cloudflare | Read the message below it: it says whether the key, the credit or free amount, the model or the internet is the reason. |
| "Restart the app to use this switch" | Stop the app with Ctrl+C and start it again. |
| "The search index has not been built" | Run step 4. |
| An answer is wrong or incomplete | Look in `data/logs/questions.log`: was the right chapter found, chosen and read? If not, ask again with the full names or limit the question to a book. |
| "The app's engine is not reachable" | Wait half a minute after starting, longer the first time, then reload the page. |
| `doctor` says a model is missing | Run step 3. |
| "The book could not be downloaded" | archive.org is not reachable or offline. Run step 4 again later; nothing was changed. |
| "The local model stopped before the answer was finished" | Close other programs, because memory probably ran out, and ask again. |
| Answers take much longer than a minute | Close other programs, above all ones that use much memory. Stop the notes command if it is running. |
| The Mac is slow while you build the index again | Stop the app first and free the language model's memory with `ollama stop gemma4:12b-it-qat`. It is loaded again with the next question. |
| "Unauthenticated requests to the HF Hub" in the Terminal | Nothing to do. This warning is harmless. |
| "No such file or directory: .venv/bin/python" | Go to the project folder first: `cd "/path/to/Ramayana Multimodal RAG"`. |
| "Another program is using port 8001", or the page does not open | Another program uses port 8001 or 8503. Stop it and start the app again. |
| "No usable notes for ... chapters" | Run step 6 again; only these chapters are written once more. |

## Your data

The language model and the search models run on your computer, and the page can only be opened from it. With *Local*, your questions are not sent to any online service. With *OpenAI*, your question, picture, and passages of the book go to OpenAI. By its own [statement](https://developers.openai.com/api/docs/guides/your-data) it does not train on them unless you agree, and keeps them for up to 30 days. With *Cloudflare*, the same goes to Cloudflare, which by its own [statement](https://developers.cloudflare.com/workers-ai/platform/data-usage/) neither keeps it nor trains on it.

The app keeps a report on every question in `data/logs/questions.log`, with the question itself but not the answer. It holds at most about 4 MB; the oldest reports are dropped. To switch it off, start the app with `RAG_QUESTION_LOG=off` in front of the command. You can delete the file at any time while the app is stopped.

## Opening the app to others

Normally only your own computer can open the page. For others there is an internet mode, which asks every visitor for a personal access code. It is ready and tested on this computer; the app has not been put on a server yet.

| Command | What it does |
|---|---|
| `python -m ramayana_rag invite "Name"` | makes a code for one person and shows it once |
| `python -m ramayana_rag remove "Name"` | takes it away at once, also from an open page |
| `RAG_HOSTED=1 python -m ramayana_rag page` | starts the app in internet mode; it needs the files made by `pack` |
| `python -m ramayana_rag pack` | collects the files a host needs in `data/host`; they hold the text of the book, so keep them private |

- **Before the code is given** nothing of the app is shown or loaded.
- **Limits:** 30 questions a day for each person (`RAG_DAILY_QUESTIONS`), one at a time, and 150 for all together (`RAG_DAILY_TOTAL`). Up to eight questions wait in line; the next reader is told to come back later. All limits are in [Security](docs/security.md).
- **Who writes for visitors:** Gemma in Ollama, or Gemma at Cloudflare with `RAG_WRITER=cloudflare`. Then there is no local model and no switch, and the limits are 10 questions a day for a person and 40 for all. The search models still run on the host and need about 4 GB.
- **OpenAI is switched off,** so that nobody spends your money, and visitors' questions are not logged. Kept are the number of questions and a journal of sign-ins, wrong codes and limits (`data/logs/security.log`); a wrong code is noted with its internet address.
- **No voices:** speaking a question and reading aloud need the owner's Mac and are switched off.
- **Fewer packages:** a host installs `requirements-host.txt`, without the vector database. Compare the packages with [osv.dev](https://osv.dev) again before every upload.
- **Codes** are kept as fingerprints in `.access`, which is never uploaded, or on a server in the secret `RAG_ACCESS`.
- **Send each code to one person,** not into a group. After an hour without a click, or after reloading the page, the code is asked for again.
- **Use it only behind an address that begins with https,** otherwise codes can be read on the way.
- The rights to the text below apply here too.

## About the text

The build step downloads the translation from archive.org to `data/ramayana/`. The text is not part of this repository, because the archive page does not show a licence; please keep your copy private. Citations such as `Kishkindha 16:14` mean book, chapter and paragraph, with Shastri's own chapter numbers.

## What is in the data folder

| Folder in `data/` | On GitHub | Why, and how to get it |
|---|---|---|
| `eval/` | yes | 138 test questions with reference answers in our own words |
| `experiments/` | only the scripts | how the search and the voice were tested; their results contain text of the book |
| `ramayana/`, `index_sections/` | no | the text of the book and its index; step 4 makes them |
| `notes/` | no | summaries of all 647 chapters; step 6 writes them |
| `models/` | no | 2.2 GB, too large for GitHub; step 7 downloads the voice |
| `logs/` | no | your own questions, with lines of the book |

## For developers

- **[Design](docs/design.md):** the agents, the search, results and weaknesses
- **[Code walkthrough](docs/code-walkthrough.md):** which function runs when, with every if and else. After a change of the code, `python docs/walkthrough_lines.py` puts its line numbers right
- **Overview on one page:** `docs/architecture-overview.html`

| Command | What it does |
|---|---|
| `python -m ramayana_rag build` | downloads the text and builds the index |
| `python -m ramayana_rag notes` | writes the chapter notes for the search and for quick answers |
| `python -m ramayana_rag page` | starts the page and the engine |
| `python -m ramayana_rag serve` | starts only the engine, on port 8001 |
| `python -m ramayana_rag doctor` | checks the setup |
| `python -m pytest` | runs the automatic tests, without models |
| `python eval/run_eval.py` | asks the 138 test questions in `data/eval/` with the real models; add `--thoughtful` for thoughtful answers instead of plain lists |

Run them with `.venv/bin/python`.

| Job | Model | Change it with |
|---|---|---|
| Answering, Local | `gemma4:12b-it-qat` | `RAG_MODEL` |
| Answering, OpenAI | `gpt-6-luna` | `RAG_OPENAI_MODEL`; how much it thinks: `RAG_OPENAI_EFFORT` |
| Answering, Cloudflare | `@cf/google/gemma-4-26b-a4b-it` | `RAG_CLOUDFLARE_MODEL` |
| Search by meaning | `Qwen/Qwen3-Embedding-0.6B` | `RAG_EMBED_MODEL`, then build again |
| Putting results in order | `BAAI/bge-reranker-v2-m3` | `RAG_RERANK_MODEL` |

The other settings are in `src/ramayana_rag/config/settings.py`.
