# Code walkthrough: which function runs when

For reading the code together. It follows the program from file to file, with every important **if** and **else**.

- **Part 1: a question**, from the click on *Ask* to the finished answer
- **Part 2: the one-time setup**, from the download of the book to the finished index

## How to read it

Every step has a number. The same number stands in the diagram and in the table below it, with the file and the line.

| To do this | Do that |
|---|---|
| See the diagrams in VS Code | Open this file and press **Cmd+Shift+V** |
| Jump to a line in VS Code | Click its link, or press **Cmd+P** and type, for example, `orchestrator.py:43` |
| Follow a call further | Click on a function name and press **F12** |

| Colour | Meaning |
|---|---|
| Green-blue | program code |
| Red | a decision: if or else |
| Yellow | the language model is called |
| Green | an answer or a finished result |
| Grey | it ends here without an answer |
| Blue | a file |

All files are in `src/ramayana_rag/`.

## A short tour in ten stops

Enough for a first look, in the order in which a question passes them:

| Stop | Line | What to show |
|---|---|---|
| 1 | [`__main__.py:83`](../src/ramayana_rag/__main__.py#L83 "_page") | the command that starts everything |
| 2 | [`page.py:294`](../src/ramayana_rag/streamlit_app/page.py#L294 "answer") | the page asks the engine and shows the growing answer |
| 3 | [`routes.py:61`](../src/ramayana_rag/api/routes.py#L61 "events") | the engine takes one question at a time |
| 4 | [`conversation.py:92`](../src/ramayana_rag/reasoning/conversation.py#L92 "ConversationAgent._events") | new question, follow-up, picture or asked before |
| 5 | [`orchestrator.py:43`](../src/ramayana_rag/agents/orchestrator.py#L43 "Orchestrator.stream") | **the heart:** the order of the agents |
| 6 | [`hierarchical.py:85`](../src/ramayana_rag/retrieval/hierarchical.py#L85 "HierarchicalSearch.look") | from chapters to sections and facts |
| 7 | [`orchestrator.py:65`](../src/ramayana_rag/agents/orchestrator.py#L65 "Orchestrator._look_over") | three agents at the same time |
| 8 | [`answerer.py:72`](../src/ramayana_rag/reasoning/answerer.py#L72 "Answerer._try") | the one call of the language model, line by line |
| 9 | [`checker.py:75`](../src/ramayana_rag/agents/checker.py#L75 "CheckerAgent._check") | nothing without a source gets through |
| 10 | [`bootstrap.py:243`](../src/ramayana_rag/bootstrap.py#L243 "build_index") | the one-time setup |

---

# Part 1: a question

| Diagram | What it covers |
|---|---|
| [1.1](#11-from-the-page-to-the-engine) | From the page to the engine |
| [1.2](#12-what-kind-of-question-is-it) | What kind of question is it? |
| [1.3](#13-the-orchestrator) | The orchestrator: who works when |
| [1.4](#14-the-search) | The search |
| [1.5](#15-coverage-feeling-and-wisdom) | Coverage, Feeling and Wisdom |
| [1.6](#16-the-writer) | The writer and the language model |
| [1.7](#17-the-checker) | The checker |
| [1.8](#18-one-quotation) | One quotation |
| [1.9](#19-the-critic) | The critic |
| [1.10](#110-other-languages) | Other languages |
| [1.11](#111-on-the-internet-door-limits-and-circuit-breaker) | On the internet: door, limits and circuit breaker |

## 1.1 From the page to the engine

The page and the engine are two programs. They talk over `http://127.0.0.1:8001`.

**On the page:** from the input to a kept question.

```mermaid
flowchart TD
    start(["The reader types, speaks or adds a picture"]):::done
    P1{{"P1 · page.py:406<br/>spoken, without text or picture?"}}:::ask
    P2["P2 · client.py:79<br/>client.hear()"]:::code
    P3["P3 · page.py:280<br/>show_heard(): correct it, then Ask"]:::code
    P4{{"P4 · page.py:411<br/>text or a picture?"}}:::ask
    wait(["Nothing to do: the page waits"]):::stop
    P5{{"P5 · page.py:413<br/>a picture that cannot be opened?"}}:::ask
    bad(["Message above the box"]):::stop
    P6["P6 · page.py:419<br/>keep the question, answering = True"]:::code
    second(["The page is drawn again: second pass"]):::done
    start --> P1
    P1 -- yes --> P2 --> P3 --> P4
    P1 -- no --> P4
    P4 -- no --> wait
    P4 -- yes --> P5
    P5 -- yes --> bad
    P5 -- no --> P6 --> second
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| P1 | [`page.py:406`](../src/ramayana_rag/streamlit_app/page.py#L406 "wait_for_engine > if sound is not None and not words") | `if sound is not None and not words.strip() and not files` | A recording has to become text first |
| P2 | [`client.py:79`](../src/ramayana_rag/streamlit_app/client.py#L79 "hear") | `hear()` | Sends it to `heard()` in `routes.py`; the Mac turns it into text in `voice/listener.py` |
| P3 | [`page.py:280`](../src/ramayana_rag/streamlit_app/page.py#L280 "show_heard") | `show_heard()` | The reader may correct a name before it is asked |
| P4 | [`page.py:411`](../src/ramayana_rag/streamlit_app/page.py#L411 "wait_for_engine > if words.strip() or files:") | `if words.strip() or files` | A new question. A clicked question arrives here too, as `state.wanted` |
| P5 | [`page.py:413`](../src/ramayana_rag/streamlit_app/page.py#L413 "wait_for_engine > if files and data is None:") | `if files and data is None` | `pictures.fitting()` made a large photo smaller just before, or could not open it |
| P6 | [`page.py:419`](../src/ramayana_rag/streamlit_app/page.py#L419 "wait_for_engine > state.picked, state.answering = None, True") | `state.answering = True`, then `st.rerun()` | Streamlit draws the whole page again from the top |

**The second pass:** the page asks, the engine works.

```mermaid
flowchart TD
    P7{{"P7 · page.py:394<br/>if state.answering"}}:::ask
    P8["P8 · page.py:294<br/>answer()"]:::code
    P9["P9 · client.py:68<br/>client.stream_answer(): POST /api/ask"]:::code
    P10{{"P10 · schemas.py:26<br/>question or picture usable?"}}:::ask
    no(["422: the page shows the reason"]):::stop
    P11["P11 · routes.py:58<br/>ask()"]:::code
    P12["P12 · streaming.py:19<br/>on_one_thread(): work on its own thread"]:::code
    P13["P13 · routes.py:90<br/>events(): one question at a time"]:::code
    go(["TranslatorAgent.stream(), diagram 1.10, then 1.2"]):::done
    P7 -- yes, on the second pass --> P8 --> P9 --> P10
    P10 -- no --> no
    P10 -- yes --> P11 --> P12 --> P13 --> go
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| P7 | [`page.py:394`](../src/ramayana_rag/streamlit_app/page.py#L394 "wait_for_engine > if state.answering:") | `if state.answering` | True on this second pass, so now the answer is fetched |
| P8 | [`page.py:294`](../src/ramayana_rag/streamlit_app/page.py#L294 "answer") | `answer()` | Shows progress and the growing answer; **Stop** ends it |
| P9 | [`client.py:68`](../src/ramayana_rag/streamlit_app/client.py#L68 "stream_answer") | `stream_answer()` | Keeps the connection open and yields one event after the other |
| P10 | [`schemas.py:26`](../src/ramayana_rag/api/schemas.py#L26 "AskRequest.something_to_answer") | `something_to_answer()` | Three checks: a usable picture, not too long, not empty |
| P11 | [`routes.py:58`](../src/ramayana_rag/api/routes.py#L58 "ask") | `ask()` | The address `/api/ask` |
| P12 | [`streaming.py:19`](../src/ramayana_rag/api/streaming.py#L19 "on_one_thread") | `on_one_thread()` | Sends a sign of life every half second. When the reader leaves, `StopSignal.stop()` cuts the connection to the model |
| P13 | [`routes.py:90`](../src/ramayana_rag/api/routes.py#L90 "events > with MODEL_LOCK:") | `with MODEL_LOCK` | The next question waits here. Errors become a message for the page a few lines below |

**On the way back** the page looks at the name of every event:

| Event | Line | What the page does |
|---|---|---|
| `wait` | [`page.py:311`](../src/ramayana_rag/streamlit_app/page.py#L311 "answer > if name == ") | nothing new; lets the page notice a click on Stop |
| `status` | [`page.py:313`](../src/ramayana_rag/streamlit_app/page.py#L313 "answer > elif name == ") | shows which step is running |
| `reading` | [`page.py:321`](../src/ramayana_rag/streamlit_app/page.py#L321 "answer > Reading the passages") | shows the chapters that are read |
| `partial` | [`page.py:326`](../src/ramayana_rag/streamlit_app/page.py#L326 "answer > answer_view.draft(") | shows the lines that are finished and checked |
| `final` | [`page.py:334`](../src/ramayana_rag/streamlit_app/page.py#L334 "answer > state.unread = not spoken") | keeps the answer; `show_answer()` draws it with its sources |
| `error` | [`page.py:337`](../src/ramayana_rag/streamlit_app/page.py#L337 "answer > return {**failed, ") | shows the reason |

## 1.2 What kind of question is it?

`ConversationAgent.stream()` only writes the report. The decisions are in `_events()`.

**First: what is really asked?**

```mermaid
flowchart TD
    M1["M1 · conversation.py:92<br/>_events()"]:::code
    M2{{"M2 · conversation.py:97<br/>if picture"}}:::ask
    M3["M3 · orchestrator.py:39<br/>see(): what does it show?"]:::model
    M4{{"M4 · conversation.py:100<br/>if not found.scene"}}:::ask
    none(["No scene of the Ramayana"]):::stop
    M5["M5 · picture.py:55<br/>PictureAgent.question()"]:::code
    M6{{"M6 · conversation.py:105<br/>follow-up such as: Why did he do that?"}}:::ask
    M7["M7 · conversation.py:49<br/>Rewriter.rewrite(): put the names in"]:::model
    full(["a question that can be understood alone"]):::done
    M1 --> M2
    M2 -- yes --> M3 --> M4
    M4 -- nothing found --> none
    M4 -- a scene --> M5 --> M6
    M2 -- no --> M6
    M6 -- yes --> M7 --> full
    M6 -- no --> full
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| M1 | [`conversation.py:92`](../src/ramayana_rag/reasoning/conversation.py#L92 "ConversationAgent._events") | `_events()` | Gets the earlier questions of this conversation, at most 5 |
| M2 | [`conversation.py:97`](../src/ramayana_rag/reasoning/conversation.py#L97 "ConversationAgent._events > if picture:") | `if picture` | Only when a picture was added |
| M3 | [`orchestrator.py:39`](../src/ramayana_rag/agents/orchestrator.py#L39 "Orchestrator.see") | `see()` → `PictureAgent.run()` | **One call of the model.** The reply is JSON with `seen` and `scene` |
| M4 | [`conversation.py:100`](../src/ramayana_rag/reasoning/conversation.py#L100 "ConversationAgent._events > if not found.scene:") | `if not found.scene` | A car or a landscape ends here |
| M5 | [`picture.py:55`](../src/ramayana_rag/agents/picture.py#L55 "PictureAgent.question") | `question()` | Makes a question out of the scene and the reader's words |
| M6 | [`conversation.py:105`](../src/ramayana_rag/reasoning/conversation.py#L105 "ConversationAgent._events > follows = ") | `follows = turns and not picture and points_back()` | `points_back()` looks for words such as he, she, that; a rule, no model |
| M7 | [`conversation.py:49`](../src/ramayana_rag/reasoning/conversation.py#L49 "Rewriter.rewrite") | `rewrite()` | **One call of the model:** "Why did he do that?" becomes a full question |

**Then: how much work is needed?**

```mermaid
flowchart TD
    M8{{"M8 · conversation.py:111<br/>if key in self._answers"}}:::ask
    mem(["The saved answer is shown: no search, no model"]):::done
    M9{{"M9 · conversation.py:119<br/>are the paragraphs of the last question enough?"}}:::ask
    M10["M10 · orchestrator.py:74<br/>stream_from(): no new search"]:::code
    M11["M11 · orchestrator.py:43<br/>Orchestrator.stream(), diagram 1.3"]:::code
    M12{{"M12 · conversation.py:133<br/>final answer with sources?"}}:::ask
    M13["M13 · conversation.py:139<br/>remember it for later"]:::code
    reply(["Answer to the page"]):::done
    M8 -- yes --> mem
    M8 -- no --> M9
    M9 -- yes --> M10 --> M12
    M9 -- no --> M11 --> M12
    M12 -- yes --> M13 --> reply
    M12 -- no --> reply
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| M8 | [`conversation.py:111`](../src/ramayana_rag/reasoning/conversation.py#L111 "ConversationAgent._events > if key in self._answers:") | `if key in self._answers` | The same words, book, kind of answer and model as before |
| M9 | [`conversation.py:119`](../src/ramayana_rag/reasoning/conversation.py#L119 "ConversationAgent._events > if follows and not quick") | `if follows and not quick and … covers()` | Would a new search find the same paragraphs first? |
| M10 | [`orchestrator.py:74`](../src/ramayana_rag/agents/orchestrator.py#L74 "Orchestrator.stream_from") | `stream_from()` | Feeling and Wisdom, then straight to the writer |
| M11 | [`orchestrator.py:43`](../src/ramayana_rag/agents/orchestrator.py#L43 "Orchestrator.stream") | `stream()` | The usual way: everything is searched |
| M12 | [`conversation.py:133`](../src/ramayana_rag/reasoning/conversation.py#L133 "ConversationAgent._events > if payload.citations:") | `if payload.citations` | A refusal is not kept |
| M13 | [`conversation.py:139`](../src/ramayana_rag/reasoning/conversation.py#L139 "ConversationAgent._remember") | `_remember()` | In memory only; at most 100 answers and 20 conversations |

## 1.3 The orchestrator

This is the function to know best. It decides by rules; no model is asked what to do next.

**First half:** search until everybody is found.

```mermaid
flowchart TD
    O1["O1 · orchestrator.py:43<br/>stream()"]:::code
    O2{{"O2 · orchestrator.py:45<br/>if the question is empty"}}:::ask
    empty(["Please type a question"]):::stop
    O3["O3 · orchestrator.py:48<br/>Board(): the shared notes"]:::code
    O4["O4 · orchestrator.py:51<br/>ResearchAgent.run(), diagram 1.4"]:::code
    O5{{"O5 · orchestrator.py:52<br/>any paragraphs found?"}}:::ask
    O6["O6 · orchestrator.py:65<br/>_look_over(): three agents, diagram 1.5"]:::code
    O7{{"O7 · orchestrator.py:53<br/>while a name is missing and rounds &lt; 2"}}:::ask
    O8["O8 · research.py:30<br/>look_again(): search for the name"]:::code
    O9{{"O9 · orchestrator.py:58<br/>if not board.evidence"}}:::ask
    none(["The text does not cover this question"]):::stop
    on(["on to _write()"]):::done
    O1 --> O2
    O2 -- yes --> empty
    O2 -- no --> O3 --> O4 --> O5
    O5 -- yes --> O6 --> O7
    O5 -- no --> O9
    O7 -- yes --> O8 --> O6
    O7 -- no --> O9
    O9 -- nothing found --> none
    O9 -- found --> on
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| O1 | [`orchestrator.py:43`](../src/ramayana_rag/agents/orchestrator.py#L43 "Orchestrator.stream") | `stream()` | Yields events: status, reading, partial, final |
| O2 | [`orchestrator.py:45`](../src/ramayana_rag/agents/orchestrator.py#L45 "Orchestrator.stream > if not question.strip():") | `if not question.strip()` | Nothing to answer |
| O3 | [`orchestrator.py:48`](../src/ramayana_rag/agents/orchestrator.py#L48 "Orchestrator.stream > board = Board(") | `Board(self._spell(question), …)` | `_spell` is `BookNames.capitals()`: "sita" becomes "Sita". Every agent reads from the board and writes to it |
| O4 | [`orchestrator.py:51`](../src/ramayana_rag/agents/orchestrator.py#L51 "Orchestrator.stream > self._research.run(board)") | `self._research.run(board)` | First round of the search |
| O5 | [`orchestrator.py:52`](../src/ramayana_rag/agents/orchestrator.py#L52 "Orchestrator.stream > missing = self._look_over(board) if board.evidence else []") | `if board.evidence else []` | Without paragraphs there is nothing to look over |
| O6 | [`orchestrator.py:65`](../src/ramayana_rag/agents/orchestrator.py#L65 "Orchestrator._look_over") | `_look_over()` | Returns the names that are still missing |
| O7 | [`orchestrator.py:53`](../src/ramayana_rag/agents/orchestrator.py#L53 "Orchestrator.stream > while missing and") | `while missing and board.rounds < MOST_ROUNDS` | `MOST_ROUNDS` is 2, so it searches again **once** |
| O8 | [`research.py:30`](../src/ramayana_rag/agents/research.py#L30 "ResearchAgent.look_again") | `look_again()` | One more search for each missing name |
| O9 | [`orchestrator.py:58`](../src/ramayana_rag/agents/orchestrator.py#L58 "Orchestrator.stream > if not board.evidence:") | `if not board.evidence` | For example when a book was chosen that does not exist |

**Second half:** write, check and correct.

```mermaid
flowchart TD
    O10["O10 · orchestrator.py:86<br/>_write()"]:::code
    O11["O11 · orchestrator.py:90<br/>for every line of WriterAgent.run(), diagram 1.6"]:::model
    O12["O12 · orchestrator.py:91<br/>preview() and review(): check the text so far"]:::code
    O13{{"O13 · orchestrator.py:92<br/>if goes_on"}}:::ask
    part(["partial: line shown on the page"]):::done
    again["status: Writing the answer again"]:::code
    O14{{"O14 · orchestrator.py:96<br/>if declines()"}}:::ask
    ref(["Refusal: not in the book"]):::stop
    O15["O15 · orchestrator.py:100<br/>CheckerAgent.run(), diagram 1.7"]:::code
    O16["O16 · orchestrator.py:101<br/>CriticAgent.run(), diagram 1.9"]:::code
    O17{{"O17 · orchestrator.py:103<br/>if not cited"}}:::ask
    O18(["O18 · orchestrator.py:106<br/>final: the finished answer"]):::done
    O10 --> O11 --> O12 --> O13
    O13 -- a new line --> part --> O11
    O13 -- the model repeated itself --> again --> O11
    O11 -- no more lines --> O14
    O14 -- yes --> ref
    O14 -- no --> O15 --> O16 --> O17
    O17 -- no source left --> ref
    O17 -- sources --> O18
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| O10 | [`orchestrator.py:86`](../src/ramayana_rag/agents/orchestrator.py#L86 "Orchestrator._write") | `_write()` | The writer writes while checker and critic work along |
| O11 | [`orchestrator.py:90`](../src/ramayana_rag/agents/orchestrator.py#L90 "Orchestrator._write > for goes_on in self._writer.run(board):") | `for goes_on in self._writer.run(board)` | Once for every finished line |
| O12 | [`orchestrator.py:91`](../src/ramayana_rag/agents/orchestrator.py#L91 "Orchestrator._write > shown = ") | `self._critic.review(self._checker.preview(board))` | The reader never sees an unchecked line |
| O13 | [`orchestrator.py:92`](../src/ramayana_rag/agents/orchestrator.py#L92 "Orchestrator._write > if not goes_on:") | `if not goes_on` / `elif shown.strip()` | False means that the writer starts again |
| O14 | [`orchestrator.py:96`](../src/ramayana_rag/agents/orchestrator.py#L96 "Orchestrator._write > if self._checker.declines(board):") | `if self._checker.declines(board)` | The model said that the passages do not hold the answer |
| O15 | [`orchestrator.py:100`](../src/ramayana_rag/agents/orchestrator.py#L100 "Orchestrator._write > self._checker.run(board)") | `self._checker.run(board)` | The whole text once more, now with a report |
| O16 | [`orchestrator.py:101`](../src/ramayana_rag/agents/orchestrator.py#L101 "Orchestrator._write > self._critic.run(board)") | `self._critic.run(board)` | Is the right person named as the speaker? |
| O17 | [`orchestrator.py:103`](../src/ramayana_rag/agents/orchestrator.py#L103 "Orchestrator._write > if not cited:") | `if not cited` | An answer without any source is no answer |
| O18 | [`orchestrator.py:106`](../src/ramayana_rag/agents/orchestrator.py#L106 "Orchestrator._write > board.missing, board.trace)  # the finished reply") | `yield "final", Answer(…)` | Text, sources, and what was done |

## 1.4 The search

No language model. A small model compares meanings (Qwen3-Embedding), another one puts texts in order (bge-reranker).

**How many searches?** The first rule that fits is used.

```mermaid
flowchart TD
    S1["S1 · research.py:22<br/>ResearchAgent.run()"]:::code
    S2["S2 · parts.py:28<br/>divide(): is the question two-sided?"]:::code
    S3{{"S3 · parts.py:32<br/>one thing against another?"}}:::ask
    S4{{"S4 · parts.py:40<br/>two names side by side?"}}:::ask
    S5{{"S5 · parts.py:43<br/>two questions in one?"}}:::ask
    S6{{"S6 · parts.py:47<br/>something that was so before?"}}:::ask
    one["one search"]:::code
    more["one more search for each side"]:::code
    S7(["S7 · research.py:40<br/>_looks(): all searches in parallel"]):::done
    S1 --> S2 --> S3
    S3 -- yes --> more
    S3 -- no --> S4
    S4 -- yes --> more
    S4 -- no --> S5
    S5 -- yes --> more
    S5 -- no --> S6
    S6 -- yes --> more
    S6 -- no --> one
    one --> S7
    more --> S7
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| S1 | [`research.py:22`](../src/ramayana_rag/agents/research.py#L22 "ResearchAgent.run") | `run()` | Divides, searches, collects |
| S2 | [`parts.py:28`](../src/ramayana_rag/retrieval/parts.py#L28 "divide") | `divide()` | Rules only. The first rule that fits is used |
| S2a | `without_place()` in the same file | `if short` | "… at Chitrakuta?" is also searched without the place |
| S3 | [`parts.py:32`](../src/ramayana_rag/retrieval/parts.py#L32 "divide > if other:") | `if other` | "How does Rama differ from Bharata?" |
| S4 | [`parts.py:40`](../src/ramayana_rag/retrieval/parts.py#L40 "divide > if pair and names") | `if pair and names(…)` | "How do Sita and Lakshmana each persuade Rama?" |
| S5 | [`parts.py:43`](../src/ramayana_rag/retrieval/parts.py#L43 "divide > if len(halves) > 1:") | `if len(halves) > 1` | "What does Ravana promise, and what does he threaten?" |
| S6 | [`parts.py:47`](../src/ramayana_rag/retrieval/parts.py#L47 "divide > if earlier and names") | `if earlier and names(…)` | "… when she had first been pleased?" |
| S7 | [`research.py:40`](../src/ramayana_rag/agents/research.py#L40 "ResearchAgent._looks") | `_looks()` | One thread for each search |

**One search:** `look()` goes through these steps, always in this order.

```mermaid
flowchart TD
    S8["S8 · hierarchical.py:88<br/>question into numbers"]:::code
    S9["S9 · hierarchical.py:92<br/>closest chapters, sections and facts"]:::code
    S10["S10 · hierarchical.py:95<br/>sections with the same words (BM25)"]:::code
    S11["S11 · hierarchical.py:97<br/>pool: at most 40 chapters"]:::code
    S12["S12 · hierarchical.py:98<br/>reranker: chapter cards, sections, facts"]:::code
    S13["S13 · hierarchical.py:39<br/>order_chapters(): merge the rankings"]:::code
    S14["S14 · hierarchical.py:48<br/>by_scene(): neighbours gain points"]:::code
    look(["a Look: chapters, sections, facts"]):::done
    S8 --> S9 --> S10 --> S11 --> S12 --> S13 --> S14 --> look
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| S8 | [`hierarchical.py:88`](../src/ramayana_rag/retrieval/hierarchical.py#L88 "HierarchicalSearch.look > vector = ") | `self._embedder.embed_query(question)` | 1,024 numbers for the meaning |
| S9 | [`hierarchical.py:92`](../src/ramayana_rag/retrieval/hierarchical.py#L92 "HierarchicalSearch.look > near_chapters = ") | `self._best(…)`, three times | Level 1: chapters. Level 2: sections and facts |
| S10 | [`hierarchical.py:95`](../src/ramayana_rag/retrieval/hierarchical.py#L95 "HierarchicalSearch.look > by_word = ") | `self._keywords.search(…)` | Finds rare names that the meaning misses |
| S11 | [`hierarchical.py:97`](../src/ramayana_rag/retrieval/hierarchical.py#L97 "HierarchicalSearch.look > pool = ") | `pool = in_turn([…])[:CHAPTERS_WEIGHED]` | The four rankings take turns |
| S12 | [`hierarchical.py:98`](../src/ramayana_rag/retrieval/hierarchical.py#L98 "HierarchicalSearch.look > by_card = ") | `self._reranker.score(…)` | Reads the question together with every candidate; the slowest part |
| S13 | [`hierarchical.py:39`](../src/ramayana_rag/retrieval/hierarchical.py#L39 "order_chapters") | `order_chapters()` | An earlier place in a ranking earns more points |
| S14 | [`hierarchical.py:48`](../src/ramayana_rag/retrieval/hierarchical.py#L48 "by_scene") | `by_scene()` | A chapter gives a fifth of its points to the ones beside it |

**What will be read?** `_fill()` decides when all searches are back.

```mermaid
flowchart TD
    S15{{"S15 · research.py:51<br/>if board.quick"}}:::ask
    S16["S16 · hierarchical.py:141<br/>collect_notes(): facts of 6 chapters"]:::code
    S17["S17 · hierarchical.py:109<br/>collect(): up to 8,000 words"]:::code
    S18{{"S18 · hierarchical.py:132<br/>is the chapter short?"}}:::ask
    whole["read all of it"]:::code
    best["best facts and sections first, up to 1,200 words"]:::code
    done(["board.evidence"]):::done
    S15 -- yes --> S16 --> done
    S15 -- no --> S17 --> S18
    S18 -- yes --> whole --> done
    S18 -- no --> best --> done
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| S15 | [`research.py:51`](../src/ramayana_rag/agents/research.py#L51 "ResearchAgent._fill > if board.quick:") | `if board.quick` | The switch *Quick answer* |
| S16 | [`hierarchical.py:141`](../src/ramayana_rag/retrieval/hierarchical.py#L141 "HierarchicalSearch.collect_notes") | `collect_notes()` | Reads the short notes instead of the book |
| S17 | [`hierarchical.py:109`](../src/ramayana_rag/retrieval/hierarchical.py#L109 "HierarchicalSearch.collect") | `collect()` | Takes chapter after chapter `if cost <= left` |
| S18 | [`hierarchical.py:132`](../src/ramayana_rag/retrieval/hierarchical.py#L132 "HierarchicalSearch.paragraphs > wanted = ") | `[] if len(text.split()) <= self._chapter_words else …` | Level 3: the paragraphs that will be read |

## 1.5 Coverage, Feeling and Wisdom

All three read the same paragraphs, at the same time, without the language model.

```mermaid
flowchart LR
    A1["A1 · orchestrator.py:67<br/>_look_over()"]:::code
    A2["A2 · coverage.py:18<br/>CoverageAgent.run()"]:::code
    A3{{"A3 · coverage.py:23<br/>is every name in the paragraphs?"}}:::ask
    miss["missing names back to the orchestrator"]:::code
    ok(["nothing is missing"]):::done
    A4{{"A4 · orchestrator.py:69<br/>if board.thoughtful"}}:::ask
    skip(["not needed for a plain list"]):::stop
    A5["A5 · feeling.py:39<br/>FeelingAgent.run()"]:::code
    A6["A6 · feeling.py:43<br/>up to 8 paragraphs marked"]:::code
    A7["A7 · wisdom.py:31<br/>WisdomAgent.run()"]:::code
    A8["A8 · wisdom.py:39<br/>up to 5 paragraphs marked"]:::code
    hint(["hints for the writer"]):::done
    A1 --> A2 --> A3
    A3 -- no --> miss
    A3 -- yes --> ok
    A1 --> A4
    A4 -- no --> skip
    A4 -- yes --> A5 --> A6 --> hint
    A4 -- yes --> A7 --> A8 --> hint
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| A1 | [`orchestrator.py:67`](../src/ramayana_rag/agents/orchestrator.py#L67 "Orchestrator._look_over > with ThreadPoolExecutor(3)") | `with ThreadPoolExecutor(3)` | Three workers side by side |
| A2 | [`coverage.py:18`](../src/ramayana_rag/agents/coverage.py#L18 "CoverageAgent.run") | `run()` | Takes the names out of the question with `names()` |
| A3 | [`coverage.py:23`](../src/ramayana_rag/agents/coverage.py#L23 "CoverageAgent.run > missing = ") | `if spellings & self._known and not spellings & words` | In the book, but not in what was found. Knows other spellings from `aliases.py` |
| A4 | [`orchestrator.py:69`](../src/ramayana_rag/agents/orchestrator.py#L69 "Orchestrator._look_over > if board.thoughtful:") | `if board.thoughtful` | The switch *Thoughtful answer* |
| A5 | [`feeling.py:39`](../src/ramayana_rag/agents/feeling.py#L39 "FeelingAgent.run") | `run()` | Counts words of eight feelings; the lists stand at the top of the file |
| A6 | [`feeling.py:43`](../src/ramayana_rag/agents/feeling.py#L43 "FeelingAgent.run > marked = ") | `marked = sorted(…)[:MOST_MARKED]` | The strongest ones, in reading order |
| A7 | [`wisdom.py:31`](../src/ramayana_rag/agents/wisdom.py#L31 "WisdomAgent.run") | `run()` | `teachings_in()` looks for wordings such as "he who …" |
| A8 | [`wisdom.py:39`](../src/ramayana_rag/agents/wisdom.py#L39 "WisdomAgent.run > marked = ") | `marked = sorted(…)[:MOST_MARKED]` | Only a hint: it recognises words, not meaning |

## 1.6 The writer

For a new question in words, this is the only call of the language model.

**Instructions and model:**

```mermaid
flowchart TD
    W1["W1 · writer.py:18<br/>WriterAgent.run()"]:::code
    W3["W3 · prompts.py:107<br/>points_messages(): the instructions"]:::code
    W2{{"W2 · prompts.py:113<br/>if thoughtful"}}:::ask
    tt["facts first, then the story"]:::code
    pt["only the facts"]:::code
    W4["W4 · answerer.py:72<br/>_try()"]:::code
    W5["W5 · model_choice.py:61<br/>ChosenModel.stream()"]:::model
    W6{{"W6 · model_choice.py:63<br/>which model is chosen?"}}:::ask
    W7["W7 · ollama_client.py:92<br/>OllamaChatModel.stream(): Gemma"]:::model
    W8["W8 · openai_client.py:109<br/>OpenAIChatModel.stream()"]:::model
    pieces(["the reply, in small pieces"]):::done
    W1 --> W3 --> W2
    W2 -- yes --> tt --> W4
    W2 -- no --> pt --> W4
    W4 --> W5 --> W6
    W6 -- Local --> W7 --> pieces
    W6 -- OpenAI or Cloudflare --> W8 --> pieces
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| W1 | [`writer.py:18`](../src/ramayana_rag/agents/writer.py#L18 "WriterAgent.run") | `run()` | Puts every line on the board as `board.draft` |
| W2 | [`prompts.py:113`](../src/ramayana_rag/reasoning/prompts.py#L113 "points_messages > return _writing_messages(") | `THOUGHTFUL_TASK … if thoughtful else POINTS_TASK` | Two different instructions; both texts stand at the top of the file |
| W3 | [`prompts.py:107`](../src/ramayana_rag/reasoning/prompts.py#L107 "points_messages") | `points_messages()` | Passages first, then the question, then the task with the hints of Feeling and Wisdom |
| W4 | [`answerer.py:72`](../src/ramayana_rag/reasoning/answerer.py#L72 "Answerer._try") | `_try()` | Called by `_points()`, at most twice |
| W5 | [`model_choice.py:61`](../src/ramayana_rag/llm/model_choice.py#L61 "ChosenModel.stream") | `stream()` | Passes the call on to the model of the switch |
| W6 | [`model_choice.py:63`](../src/ramayana_rag/llm/model_choice.py#L63 "ChosenModel.stream > yield from") | `self._models[self._choice.current]` | `local`, `openai` or `cloudflare` |
| W7 | [`ollama_client.py:92`](../src/ramayana_rag/llm/ollama_client.py#L92 "OllamaChatModel.stream") | `stream()` | Raises an error when Ollama breaks off |
| W8 | [`openai_client.py:109`](../src/ramayana_rag/llm/openai_client.py#L109 "OpenAIChatModel.stream") | `stream()` | The question and the passages leave the computer only here and in `chat()`. For Cloudflare, `CloudflareChatModel` uses the same function with another address |

**Line by line:** what `_try()` does with the reply.

```mermaid
flowchart TD
    W9["W9 · answerer.py:82<br/>for every finished line"]:::code
    W10{{"W10 · answerer.py:89<br/>does it refuse?"}}:::ask
    ref(["only the refusal is passed on"]):::stop
    W11{{"W11 · answerer.py:95<br/>are there 8 points already?"}}:::ask
    W12{{"W12 · answerer.py:97<br/>the same line again?"}}:::ask
    W13["W13 · answerer.py:68<br/>START_AGAIN: once more with the steadier model"]:::code
    W14["W14 · citations.py:60<br/>name_numbers(): [3] becomes [Ayodhya 27:3]"]:::code
    line(["line to the board, then checked"]):::done
    W15{{"W15 · answerer.py:104<br/>stopped at the greatest length?"}}:::ask
    W16["W16 · writer.py:28<br/>CUT: the reader is told"]:::code
    fin(["all lines written"]):::done
    W9 -- a line --> W10
    W10 -- yes --> ref
    W10 -- no --> W11
    W11 -- yes: point left out --> W9
    W11 -- no --> W12
    W12 -- yes --> W13
    W12 -- no --> W14 --> line --> W9
    W9 -- the reply is over --> W15
    W15 -- yes --> W16 --> fin
    W15 -- no --> fin
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| W9 | [`answerer.py:82`](../src/ramayana_rag/reasoning/answerer.py#L82 "Answerer._try > for line in filter(") | `for line in filter(str.strip, finished)` | The reply arrives in small pieces and is cut into lines |
| W10 | [`answerer.py:89`](../src/ramayana_rag/reasoning/answerer.py#L89 "Answerer._try > if not seen and _refuses(line):") | `if not seen and _refuses(line)` | "The text does not cover this question" |
| W11 | [`answerer.py:95`](../src/ramayana_rag/reasoning/answerer.py#L95 "Answerer._try > if _ITEM.match(line) and written == MOST_POINTS:") | `if … written == MOST_POINTS` | A plain list ends after 8 points; a thoughtful answer goes on with the story |
| W12 | [`answerer.py:97`](../src/ramayana_rag/reasoning/answerer.py#L97 "Answerer._try > if _words(line) in seen:") | `if _words(line) in seen` | The model turns in circles |
| W13 | [`answerer.py:68`](../src/ramayana_rag/reasoning/answerer.py#L68 "Answerer._points > if stuck and") | `if stuck and self._steadier is not None` | The lines so far do not count |
| W14 | [`citations.py:60`](../src/ramayana_rag/reasoning/citations.py#L60 "name_numbers") | `name_numbers()` | The model writes short numbers, the code turns them into places of the book |
| W15 | [`answerer.py:104`](../src/ramayana_rag/reasoning/answerer.py#L104 "Answerer._try > except ReplyCut:") | `except ReplyCut` | The unfinished last line is left out |
| W16 | [`writer.py:28`](../src/ramayana_rag/agents/writer.py#L28 "WriterAgent.run > if line is CUT:") | `if line is CUT` | Sets the note below the answer |

## 1.7 The checker

`preview()` runs after every line, `run()` once at the end. Both use `_check()`.

**First pass:** sources and quotations, line by line.

```mermaid
flowchart TD
    C1["C1 · checker.py:75<br/>_check()"]:::code
    C2["C2 · citations.py:85<br/>drop_unknown(): remove invented sources"]:::code
    C3["C3 · checker.py:81<br/>for every line"]:::code
    C4{{"C4 · checker.py:84<br/>a scene from today, or the question to the reader?"}}:::ask
    keep0["keep as it is: not from the book"]:::code
    C5["C5 · citations.py:210<br/>drop_unquoted(): diagram 1.8"]:::code
    C6["C6 · checker.py:89<br/>_facts(): which places do the facts name?"]:::code
    next(["second pass"]):::done
    C1 --> C2 --> C3 --> C4
    C4 -- yes --> keep0 --> C6
    C4 -- no --> C5 --> C6 --> next
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| C1 | [`checker.py:75`](../src/ramayana_rag/agents/checker.py#L75 "CheckerAgent._check") | `_check()` | Returns the clean text and lists of everything that had to go |
| C2 | [`citations.py:85`](../src/ramayana_rag/reasoning/citations.py#L85 "drop_unknown") | `drop_unknown()` | A place that was not among the paragraphs is no source |
| C3 | [`checker.py:81`](../src/ramayana_rag/agents/checker.py#L81 "CheckerAgent._check > for line in checked.text.splitlines():") | `for line in …` | First pass: quotations |
| C4 | [`checker.py:84`](../src/ramayana_rag/agents/checker.py#L84 "CheckerAgent._check > kept, wrong = ") | `if part and part not in _SOURCED` | "What stays with us" and "A question for you" |
| C5 | [`citations.py:210`](../src/ramayana_rag/reasoning/citations.py#L210 "drop_unquoted") | `drop_unquoted()` | Goes on to `_settle_line()` and `_settle_sentence()` |
| C6 | [`checker.py:89`](../src/ramayana_rag/agents/checker.py#L89 "CheckerAgent._check > facts = ") | `facts = _facts(…) \| _facts(…)` | Places before and after the sources were corrected |

**Second pass:** does every line stand on the book?

```mermaid
flowchart TD
    C7{{"C7 · checker.py:91<br/>part of the story?"}}:::ask
    C8{{"C8 · checker.py:115<br/>_founded(): does it rest on a fact?"}}:::ask
    C9{{"C9 · checker.py:121<br/>_felt(), only for The story: is the feeling in the book?"}}:::ask
    C10{{"C10 · checker.py:99<br/>is a source left, or is none needed?"}}:::ask
    gone(["taken out and reported"]):::stop
    C11(["C11 · checker.py:102<br/>the line stays; points are counted again"]):::done
    C7 -- yes --> C8
    C8 -- no --> gone
    C8 -- yes --> C9
    C9 -- no --> gone
    C9 -- yes --> C10
    C7 -- no --> C10
    C10 -- no --> gone
    C10 -- yes --> C11
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| C7 | [`checker.py:91`](../src/ramayana_rag/agents/checker.py#L91 "CheckerAgent._check > if part in _SOURCED:") | `if part in _SOURCED` | "The story" and "The deeper reason" |
| C8 | [`checker.py:115`](../src/ramayana_rag/agents/checker.py#L115 "CheckerAgent._founded") | `_founded()` | A sentence about another event goes |
| C9 | [`checker.py:121`](../src/ramayana_rag/agents/checker.py#L121 "CheckerAgent._felt") | `_felt()` | Only for "The story" |
| C10 | [`checker.py:99`](../src/ramayana_rag/agents/checker.py#L99 "CheckerAgent._check > if (not part or part in _SOURCED) and not") | `if … not extract_citations(kept)` | No source, no line. The two parts about today need none |
| C11 | [`checker.py:102`](../src/ramayana_rag/agents/checker.py#L102 "CheckerAgent._check > number += 1") | `number += 1` | No gap in the numbering |

## 1.8 One quotation

What happens to words between quotation marks.

```mermaid
flowchart TD
    Q1["Q1 · citations.py:162<br/>_settle_sentence()"]:::code
    Q2{{"Q2 · citations.py:171<br/>word for word in the cited paragraph?"}}:::ask
    fine(["nothing to change: the source is right"]):::done
    Q3{{"Q3 · citations.py:176<br/>word for word in another paragraph?"}}:::ask
    Q4{{"Q4 · citations.py:179<br/>only a word or two different?"}}:::ask
    Q5{{"Q5 · citations.py:180<br/>longer than two words?"}}:::ask
    Q6(["Q6 · citations.py:191<br/>invented: the sentence goes"]):::stop
    emph(["only emphasis: marks removed, source stays"]):::done
    Q7["Q7 · citations.py:183<br/>marks removed: no longer shown as a quotation"]:::code
    Q8{{"Q8 · citations.py:186<br/>is this paragraph cited already?"}}:::ask
    Q9{{"Q9 · citations.py:194<br/>does the old source hold another quotation?"}}:::ask
    rep(["source replaced"]):::done
    add(["second source added"]):::done
    Q1 --> Q2
    Q2 -- yes --> fine
    Q2 -- no --> Q3
    Q3 -- yes --> Q9
    Q3 -- no --> Q4
    Q4 -- yes --> Q7 --> Q8
    Q4 -- no --> Q5
    Q5 -- yes --> Q6
    Q5 -- no --> emph
    Q8 -- yes --> fine
    Q8 -- no --> Q9
    Q9 -- no --> rep
    Q9 -- yes --> add
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| Q1 | [`citations.py:162`](../src/ramayana_rag/reasoning/citations.py#L162 "_settle_sentence") | `_settle_sentence()` | Once for every sentence, for every quotation in it |
| Q2 | [`citations.py:171`](../src/ramayana_rag/reasoning/citations.py#L171 "_settle_sentence > if _supported(phrase, haystack):") | `if _supported(phrase, haystack)` | Capitals, accents and line breaks do not matter |
| Q3 | [`citations.py:176`](../src/ramayana_rag/reasoning/citations.py#L176 "_settle_sentence > source = next(") | `source = next(…)` | One or two words count only within the cited chapter |
| Q4 | [`citations.py:179`](../src/ramayana_rag/reasoning/citations.py#L179 "_settle_sentence > close = ") | `close = … >= CLOSE_ENOUGH` | Three quarters of the longer words are there |
| Q5 | [`citations.py:180`](../src/ramayana_rag/reasoning/citations.py#L180 "_settle_sentence > if not close and not short:") | `if not close and not short` | `SHORT_PHRASE` is 2 words |
| Q6 | [`citations.py:191`](../src/ramayana_rag/reasoning/citations.py#L191 "_settle_sentence > return None, missing") | `return None, missing` | Told to the reader as "Unsupported quotes removed" |
| Q7 | [`citations.py:183`](../src/ramayana_rag/reasoning/citations.py#L183 "_settle_sentence > sentence = re.sub(") | `sentence = re.sub(…)` | The words stay, without quotation marks |
| Q8 | [`citations.py:186`](../src/ramayana_rag/reasoning/citations.py#L186 "_settle_sentence > if source in pool:") | `if source in pool` | Then the source in the sentence was right |
| Q9 | [`citations.py:194`](../src/ramayana_rag/reasoning/citations.py#L194 "_settle_sentence > sentence = _TAG.sub(") | `if len(cited) == 1 and not confirmed else …` | A right source is never thrown away |

## 1.9 The critic

The checker makes sure that the words are in the book. The critic makes sure who says them.

```mermaid
flowchart TD
    K1["K1 · critic.py:41<br/>review(): every sentence"]:::code
    K2{{"K2 · critic.py:48<br/>_turned(): speaker and listener changed places?"}}:::ask
    out(["sentence taken out"]):::stop
    K3{{"K3 · critic.py:88<br/>_mistake(): quotation with a named speaker?"}}:::ask
    K4{{"K4 · critic.py:91<br/>_named(): only he or she?"}}:::ask
    same(["unchanged"]):::done
    K5{{"K5 · critic.py:95<br/>does the book name another speaker?"}}:::ask
    K6(["K6 · critic.py:57<br/>In the book, it is Rama who says ..."]):::done
    K1 --> K2
    K2 -- yes --> out
    K2 -- no --> K3
    K3 -- no --> same
    K3 -- yes --> K4
    K4 -- yes: not certain --> same
    K4 -- no --> K5
    K5 -- no, or not plain --> same
    K5 -- yes --> K6
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| K1 | [`critic.py:41`](../src/ramayana_rag/agents/critic.py#L41 "CriticAgent.review") | `review()` | Line by line, sentence by sentence |
| K2 | [`critic.py:48`](../src/ramayana_rag/agents/critic.py#L48 "CriticAgent.review > if turned:") | `if turned` | "Lakshmana urges Rama", but the book says the opposite |
| K3 | [`critic.py:88`](../src/ramayana_rag/agents/critic.py#L88 "CriticAgent._mistake > if not found or") | `if not found or … or not _SAYS.search(…)` | At least four words, and somebody is said to speak |
| K4 | [`critic.py:91`](../src/ramayana_rag/agents/critic.py#L91 "CriticAgent._mistake > if named is None:") | `if named is None` | It changes nothing without proof |
| K5 | [`critic.py:95`](../src/ramayana_rag/agents/critic.py#L95 "CriticAgent._mistake > speaker = ") | `speaker = self._speaker(…)` | Reads the chapter with the rules in `retrieval/speakers.py` |
| K6 | [`critic.py:57`](../src/ramayana_rag/agents/critic.py#L57 "CriticAgent.review > In the book, it is") | `sentences[number] = …` | A plain sentence takes the place of the wrong one |

---

## 1.10 Other languages

The translator stands around everything from 1.2 to 1.9. An English question passes through without a call of the model.

```mermaid
flowchart TD
    ask(["routes.py: a question arrives"]):::done
    L1["L1 · translator.py:44<br/>TranslatorAgent.stream()"]:::code
    L2["L2 · known.py:66<br/>answer_language(): which language?"]:::code
    L3{{"L3 · known.py:71<br/>needs_english()?"}}:::ask
    L4["L4 · translator.py:65<br/>_question(): the model puts it into English"]:::model
    team["Diagrams 1.2 to 1.9, in English"]:::code
    L5{{"L5 · translator.py:60<br/>answer wanted in English?"}}:::ask
    same(["The answer as it is"]):::done
    L6["L6 · translator.py:27<br/>_parts(): take off numbers, headings, sources"]:::code
    L7["L7 · translator.py:101<br/>_translate(): the model translates the lines"]:::model
    L8{{"L8 · faults.py:68<br/>faults(): letters, names, numbers right?"}}:::ask
    L9["L9 · translator.py:122<br/>keep the line and show it"]:::code
    L10{{"L10 · translator.py:108<br/>first try?"}}:::ask
    stay["The line stays in English"]:::code
    L11(["L11 · translator.py:84<br/>final answer, with the English text"]):::done
    ask --> L1 --> L2 --> L3
    L3 -- yes --> L4 --> team
    L3 -- no --> team
    team --> L5
    L5 -- yes --> same
    L5 -- no --> L6 --> L7 --> L8
    L8 -- yes --> L9 --> L11
    L8 -- no --> L10
    L10 -- yes, with the reason --> L7
    L10 -- no --> stay --> L11
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| L1 | [`translator.py:44`](../src/ramayana_rag/agents/translator.py#L44 "TranslatorAgent.stream") | `stream()` | Same events as the team, so the page needs no other code |
| L2 | [`known.py:66`](../src/ramayana_rag/languages/known.py#L66 "answer_language") | `answer_language()` | The chosen language, otherwise the script of the question; the page uses the same function |
| L3 | [`known.py:71`](../src/ramayana_rag/languages/known.py#L71 "needs_english") | `needs_english()` | True for other letters, or when another language is chosen and the question holds no common English word |
| L4 | [`translator.py:65`](../src/ramayana_rag/agents/translator.py#L65 "TranslatorAgent._question") | `_question()` | One short call. An unusable reply is ignored and the question is searched as it was typed |
| L5 | [`translator.py:60`](../src/ramayana_rag/agents/translator.py#L60 "TranslatorAgent.stream > if code == ENGLISH") | `if code == ENGLISH` | Nothing to translate |
| L6 | [`translator.py:27`](../src/ramayana_rag/agents/translator.py#L27 "_parts") | `_parts()` | The model cannot damage what it does not see |
| L7 | [`translator.py:101`](../src/ramayana_rag/agents/translator.py#L101 "TranslatorAgent._translate") | `_translate()` | One call for all lines; each is used as soon as it is complete. Lines translated before are taken from memory |
| L8 | [`faults.py:68`](../src/ramayana_rag/languages/faults.py#L68 "faults") | `faults()` | No language model. Returns what is wrong, in words |
| L9 | [`translator.py:122`](../src/ramayana_rag/agents/translator.py#L122 "TranslatorAgent._translate > done[at] = words") | `done[at] = words` | The page shows it in place of the English line |
| L10 | [`translator.py:108`](../src/ramayana_rag/agents/translator.py#L108 "TranslatorAgent._translate > for chat in") | `for chat in (self._chat, self._freer)` | The second try gets only the lines with a fault, the reasons, and a model with a little chance |
| L11 | [`translator.py:84`](../src/ramayana_rag/agents/translator.py#L84 "TranslatorAgent._answer > yield ") | `yield "final"` | A note says how many lines stayed in English; `english` holds the checked text |

## 1.11 On the internet: door, limits and circuit breaker

Only with `RAG_HOSTED=1`, except V7 to V11, which always work. More in [Security](security.md).

```mermaid
flowchart TD
    come(["Somebody opens the address"]):::done
    V1{{"V1 · shield.py:31<br/>Shield: within the limits of the address?"}}:::ask
    no1(["429, 413 or 404"]):::stop
    V2{{"V2 · door.py:37<br/>visitor(): signed in?"}}:::ask
    V3{{"V3 · codes.py:36<br/>who(): is the code on the list?"}}:::ask
    no2(["Not valid; noted in the journal"]):::stop
    V4["V4 · page.py:371<br/>the page is drawn"]:::code
    V5{{"V5 · limits.py:62<br/>turn(): a question left, and none running?"}}:::ask
    no3(["The reason, and when to come back"]):::stop
    V6["V6 · routes.py:61<br/>events(): the engine gets the question"]:::code
    V7{{"V7 · line.py:21<br/>join(): room in the line?"}}:::ask
    no4(["Many people are asking"]):::stop
    V8["V8 · line.py:30<br/>ahead(): wait, and say how many are ahead"]:::code
    V9{{"V9 · breaker.py:23<br/>wait(): may the model be asked?"}}:::ask
    no5(["Refused at once, with the seconds to wait"]):::stop
    V10["V10 · guarded.py:44<br/>stream(): the model writes; good() or bad()"]:::model
    V11["V11 · plain_words.py:15<br/>only_words(): no HTML, no links"]:::code
    out(["Checker and critic, diagrams 1.7 to 1.9"]):::done
    come --> V1
    V1 -- no --> no1
    V1 -- yes --> V2
    V2 -- no --> V3
    V3 -- no --> no2
    V3 -- yes --> V4
    V2 -- yes --> V4
    V4 --> V5
    V5 -- no --> no3
    V5 -- yes --> V6 --> V7
    V7 -- no --> no4
    V7 -- yes --> V8 --> V9
    V9 -- no --> no5
    V9 -- yes --> V10 --> V11 --> out
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| V1 | [`shield.py:31`](../src/ramayana_rag/streamlit_app/shield.py#L31 "Shield") | `Shield` | Counts requests, uploads and open pages of every address, and adds the security headers to every reply |
| V2 | [`door.py:37`](../src/ramayana_rag/streamlit_app/door.py#L37 "visitor") | `visitor()` | Called first at every drawing; `st.stop()` at its end means that nothing below is run |
| V3 | [`codes.py:36`](../src/ramayana_rag/access/codes.py#L36 "who") | `who()` | Compares fingerprints; the time it takes gives nothing away |
| V4 | [`page.py:371`](../src/ramayana_rag/streamlit_app/page.py#L371 "wait_for_engine > door.visitor()") | `door.visitor() if HOSTED` | On the owner's computer there is no door |
| V5 | [`limits.py:62`](../src/ramayana_rag/access/limits.py#L62 "Limits.turn") | `turn()` | Raises `Refused` for the day, for everybody together, for the pace, or for a second question at the same time; the turn is given back in every case |
| V6 | [`routes.py:61`](../src/ramayana_rag/api/routes.py#L61 "events") | `events()` | On a thread of its own for each question |
| V7 | [`line.py:21`](../src/ramayana_rag/resilience/line.py#L21 "WaitingLine.join") | `join()` | Returns `None` when eight questions are in the app |
| V8 | [`line.py:30`](../src/ramayana_rag/resilience/line.py#L30 "WaitingLine.ahead") | `ahead()` | Zero means: our turn. Somebody who leaves gives the place back |
| V9 | [`breaker.py:23`](../src/ramayana_rag/resilience/breaker.py#L23 "CircuitBreaker.wait") | `wait()` | Closed: go. Open: not for 30 seconds. Afterwards one request tries |
| V10 | [`guarded.py:44`](../src/ramayana_rag/llm/guarded.py#L44 "GuardedModel.stream") | `stream()` | The first piece counts as good, a failure of the service as bad; Stop counts as neither |
| V11 | [`plain_words.py:15`](../src/ramayana_rag/reasoning/plain_words.py#L15 "only_words") | `only_words()` | Every line of the writer, every translation and what is seen in a picture |

# Part 2: the one-time setup

| Diagram | Command | How often |
|---|---|---|
| [2.1](#21-building-the-index) | `python -m ramayana_rag build` | once, a few minutes |
| [2.2](#22-from-one-text-to-chapters) | part of `build` | once |
| [2.3](#23-writing-the-chapter-notes) | `python -m ramayana_rag notes` | once, about 3½ hours |
| [2.4](#24-starting-the-app) | `python -m ramayana_rag page` | at every start; the numbers are made the first time |

## 2.1 Building the index

**Getting the book:**

```mermaid
flowchart TD
    B1["B1 · __main__.py:179<br/>main(): which command?"]:::code
    B2["B2 · __main__.py:25<br/>_build()"]:::code
    B3["B3 · bootstrap.py:243<br/>build_index(): a new folder beside the old one"]:::code
    B4["B4 · bootstrap.py:260<br/>build_pipeline(): creates every part"]:::code
    B5["B5 · pipeline.py:42<br/>IngestionPipeline.run()"]:::code
    B6{{"B6 · downloader.py:22<br/>Downloader.fetch(): is the book already here?"}}:::ask
    B7["B7 · bootstrap.py:228<br/>download from archive.org"]:::code
    B8{{"B8 · downloader.py:25<br/>is it really the book?"}}:::ask
    B9(["B9 · downloader.py:26<br/>NotTheBook: message, nothing was changed"]):::stop
    raw[("shastri_full.txt")]:::store
    B1 -- build --> B2 --> B3 --> B4 --> B5 --> B6
    B6 -- yes --> raw
    B6 -- no --> B7 --> B8
    B8 -- no --> B9
    B8 -- yes --> raw
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| B1 | [`__main__.py:179`](../src/ramayana_rag/__main__.py#L179 "main") | `main()` | `table[args.command]()` calls the function for the command |
| B2 | [`__main__.py:25`](../src/ramayana_rag/__main__.py#L25 "_build") | `_build()` | `except (httpx.HTTPError, NotTheBook)` prints what to do |
| B3 | [`bootstrap.py:243`](../src/ramayana_rag/bootstrap.py#L243 "build_index") | `build_index()` | `finally` removes half an index, also after Ctrl+C |
| B4 | [`bootstrap.py:260`](../src/ramayana_rag/bootstrap.py#L260 "build_pipeline") | `build_pipeline()` | The only place that decides which parts are used |
| B5 | [`pipeline.py:42`](../src/ramayana_rag/ingestion/pipeline.py#L42 "IngestionPipeline.run") | `run()` | **Five lines, five steps.** The best place to begin |
| B6 | [`downloader.py:22`](../src/ramayana_rag/ingestion/downloader.py#L22 "Downloader.fetch > if dest.exists() and") | `if dest.exists() and self._is_book(…)` | No second download |
| B7 | [`bootstrap.py:228`](../src/ramayana_rag/bootstrap.py#L228 "_http_get_text") | `_http_get_text()` | About 3.9 MB of text |
| B8 | [`downloader.py:25`](../src/ramayana_rag/ingestion/downloader.py#L25 "Downloader.fetch > if not self._is_book(text):") | `if not self._is_book(text)` | A notice such as "temporarily offline" is not kept |
| B9 | [`downloader.py:26`](../src/ramayana_rag/ingestion/downloader.py#L26 "Downloader.fetch > raise NotTheBook(f") | `raise NotTheBook` | Caught in `_build()` |

**From the text to the index:** `build()` fills the three stores one after the other.

```mermaid
flowchart TD
    text[("shastri_full.txt")]:::store
    B10["B10 · shastri_cleaner.py:15<br/>clean_shastri()"]:::code
    B11["B11 · shastri_parser.py:127<br/>parse_shastri(), diagram 2.2"]:::code
    B12["B12 · section_chunker.py:16<br/>SectionChunker.split()"]:::code
    B13["B13 · builder.py:29<br/>IndexBuilder.build()"]:::code
    B14["B14 · builder.py:31<br/>1. embed(): 1,024 numbers for each section"]:::code
    B15[("B15 · builder.py:32<br/>ChromaVectorStore.add(): vectors/")]:::store
    B16[("B16 · builder.py:33<br/>2. BM25KeywordIndex.add(): keywords.pkl")]:::store
    B17[("B17 · builder.py:38<br/>3. JsonParentStore.put(): parents.json")]:::store
    B18{{"B18 · bootstrap.py:251<br/>is there an old index?"}}:::ask
    B19["B19 · bootstrap.py:252<br/>move the old one aside"]:::code
    B20(["B20 · bootstrap.py:253<br/>the new index takes its place"]):::done
    text --> B10 --> B11 --> B12 --> B13
    B13 --> B14 --> B15 --> B18
    B13 --> B16 --> B18
    B13 --> B17 --> B18
    B18 -- yes --> B19 --> B20
    B18 -- no --> B20
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| B10 | [`shastri_cleaner.py:15`](../src/ramayana_rag/ingestion/shastri_cleaner.py#L15 "clean_shastri") | `clean_shastri()` | Page headers and front matter out |
| B11 | [`shastri_parser.py:127`](../src/ramayana_rag/ingestion/shastri_parser.py#L127 "parse_shastri") | `parse_shastri()` | 7 books, 647 chapters, 10,085 paragraphs |
| B12 | [`section_chunker.py:16`](../src/ramayana_rag/ingestion/section_chunker.py#L16 "SectionChunker.split") | `split()` → `_sections()` | About 200 words each, a new one every 120 words, never across chapters: 3,227 sections |
| B13 | [`builder.py:29`](../src/ramayana_rag/indexing/builder.py#L29 "IndexBuilder.build") | `build()` | Fills three stores |
| B14 | [`builder.py:31`](../src/ramayana_rag/indexing/builder.py#L31 "IndexBuilder.build > vectors = ") | `self._embedder.embed(…)` | `Qwen3-Embedding-0.6B`; the slowest step |
| B15 | [`builder.py:32`](../src/ramayana_rag/indexing/builder.py#L32 "IndexBuilder.build > self._vector_store.add") | `self._vector_store.add(…)` | For the search by meaning |
| B16 | [`builder.py:33`](../src/ramayana_rag/indexing/builder.py#L33 "IndexBuilder.build > self._keyword_index.add") | `self._keyword_index.add(…)` | For the search by words |
| B17 | [`builder.py:38`](../src/ramayana_rag/indexing/builder.py#L38 "IndexBuilder.build > self._parent_store.put") | `self._parent_store.put(…)` | The full chapters; sources are opened from here |
| B18 | [`bootstrap.py:251`](../src/ramayana_rag/bootstrap.py#L251 "build_index > if settings.index_dir.exists():") | `if settings.index_dir.exists()` | Not at the first build |
| B19 | [`bootstrap.py:252`](../src/ramayana_rag/bootstrap.py#L252 "build_index > settings.index_dir.rename(old)") | `settings.index_dir.rename(old)` | Removed at the end |
| B20 | [`bootstrap.py:253`](../src/ramayana_rag/bootstrap.py#L253 "build_index > new.rename(settings.index_dir)") | `new.rename(settings.index_dir)` | Only a complete index is ever used |

## 2.2 From one text to chapters

`chapter_records()` reads the cleaned text line by line and asks for each line what it is.

**What is this line?** The first answer that fits is used.

```mermaid
flowchart TD
    T1["T1 · shastri_parser.py:106<br/>chapter_records(): for every line"]:::code
    T2{{"T2 · shastri_parser.py:108<br/>heading of a book?"}}:::ask
    T3["T3 · shastri_parser.py:110<br/>flush(), then a new book"]:::code
    T4{{"T4 · shastri_parser.py:112<br/>before the first book?"}}:::ask
    skip(["line ignored"]):::stop
    T5{{"T5 · shastri_parser.py:114<br/>GLOSSARY?"}}:::ask
    stop["flush(), stop reading until the next book"]:::code
    T6{{"T6 · shastri_parser.py:117<br/>heading of a chapter?"}}:::ask
    T7["T7 · shastri_parser.py:30<br/>flush(), then chapter_number()"]:::code
    T8{{"T8 · shastri_parser.py:42<br/>number too high?"}}:::ask
    err(["ValueError: a heading was lost"]):::stop
    new["begin a new chapter"]:::code
    T9{{"T9 · shastri_parser.py:121<br/>inside a chapter?"}}:::ask
    T10["T10 · shastri_parser.py:122<br/>keep the line"]:::code
    T1 --> T2
    T2 -- yes --> T3
    T2 -- no --> T4
    T4 -- yes --> skip
    T4 -- no --> T5
    T5 -- yes --> stop
    T5 -- no --> T6
    T6 -- yes --> T7 --> T8
    T8 -- yes --> err
    T8 -- no --> new
    T6 -- no --> T9
    T9 -- yes --> T10
    T9 -- no --> skip
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| T1 | [`shastri_parser.py:106`](../src/ramayana_rag/ingestion/shastri_parser.py#L106 "chapter_records > for line in text.splitlines():") | `for line in text.splitlines()` | About 3.9 MB, line by line |
| T2 | [`shastri_parser.py:108`](../src/ramayana_rag/ingestion/shastri_parser.py#L108 "chapter_records > if book and") | `if book and … in ROMAN_BOOKS` | "BOOK II" |
| T3 | [`shastri_parser.py:110`](../src/ramayana_rag/ingestion/shastri_parser.py#L110 "chapter_records > kanda = KANDA_NAMES[") | `kanda = KANDA_NAMES[…]` | Bala, Ayodhya, Aranya, …; `flush()` saves the chapter before it |
| T4 | [`shastri_parser.py:112`](../src/ramayana_rag/ingestion/shastri_parser.py#L112 "chapter_records > elif kanda is None:") | `elif kanda is None` | Front matter |
| T5 | [`shastri_parser.py:114`](../src/ramayana_rag/ingestion/shastri_parser.py#L114 "chapter_records > elif GLOSSARY_PATTERN") | `elif GLOSSARY_PATTERN.match(line)` | It ends a book |
| T6 | [`shastri_parser.py:117`](../src/ramayana_rag/ingestion/shastri_parser.py#L117 "chapter_records > elif CHAPTER_PATTERN") | `elif CHAPTER_PATTERN.match(line)` | Also when the scan shows "CHAFTER l2" |
| T7 | [`shastri_parser.py:30`](../src/ramayana_rag/ingestion/shastri_parser.py#L30 "chapter_number") | `chapter_number()` | `flush()` saved the chapter before it one line earlier. Letters that look like digits become digits |
| T8 | [`shastri_parser.py:42`](../src/ramayana_rag/ingestion/shastri_parser.py#L42 "chapter_number > if value > expected:") | `if value > expected` | A smaller number is a misprint, and the expected one is used |
| T9 | [`shastri_parser.py:121`](../src/ramayana_rag/ingestion/shastri_parser.py#L121 "chapter_records > elif reading:") | `elif reading` | Only text that belongs to a chapter |
| T10 | [`shastri_parser.py:122`](../src/ramayana_rag/ingestion/shastri_parser.py#L122 "chapter_records > body.append(line)") | `body.append(line)` | Collected until the next heading |

**Saving a chapter:** `flush()` is called at every new heading and at the end.

```mermaid
flowchart TD
    T11["T11 · shastri_parser.py:99<br/>flush(): the kept lines become paragraphs"]:::code
    T12{{"T12 · shastri_parser.py:80<br/>is the first block a short title?"}}:::ask
    title["it becomes the chapter's title"]:::code
    rec(["one Passage for each paragraph"]):::done
    T11 --> T12
    T12 -- yes --> title --> rec
    T12 -- no --> rec
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| T11 | [`shastri_parser.py:99`](../src/ramayana_rag/ingestion/shastri_parser.py#L99 "flush") | `flush()` → `split_paragraphs()` | A blank line ends a paragraph |
| T12 | [`shastri_parser.py:80`](../src/ramayana_rag/ingestion/shastri_parser.py#L80 "split_summary > if paras and is_summary") | `if paras and is_summary(paras[0])` | Short and without a full stop at the end |

## 2.3 Writing the chapter notes

The language model reads every chapter once and writes 5 to 8 facts. It can be stopped and continued.

```mermaid
flowchart TD
    N1["N1 · __main__.py:40<br/>_notes()"]:::code
    N2["N2 · note_writer.py:26<br/>NoteWriter.run()"]:::code
    N3{{"N3 · note_writer.py:29<br/>for every chapter without notes"}}:::ask
    N4{{"N4 · bootstrap.py:280<br/>give_way(): is a question being answered?"}}:::ask
    pause["wait two seconds"]:::code
    N5["N5 · note_writer.py:38<br/>_write(): first try"]:::model
    N6{{"N6 · note_store.py:23<br/>usable(): a fact with a source?"}}:::ask
    N7["N7 · note_writer.py:45<br/>once more with the steadier model"]:::model
    N8{{"N8 · note_writer.py:32<br/>usable now?"}}:::ask
    N9(["N9 · note_writer.py:33<br/>unfinished: tried again next time"]):::stop
    N10[("N10 · note_store.py:45<br/>NoteStore.put(): notes.json")]:::store
    N11(["N11 · __main__.py:52<br/>all chapters done; unfinished ones are named"]):::done
    N1 --> N2 --> N3
    N3 -- the next one --> N4
    N4 -- yes --> pause --> N4
    N4 -- no --> N5 --> N6
    N6 -- yes --> N10
    N6 -- no --> N7 --> N8
    N8 -- yes --> N10 --> N3
    N8 -- no --> N9 --> N3
    N3 -- none left --> N11
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| N1 | [`__main__.py:40`](../src/ramayana_rag/__main__.py#L40 "_notes") | `_notes()` | `except LLMUnavailableError`: Ollama is missing, what was written is saved |
| N2 | [`note_writer.py:26`](../src/ramayana_rag/ingestion/note_writer.py#L26 "NoteWriter.run") | `run()` | Yields after every chapter, for the progress in the Terminal |
| N3 | [`note_writer.py:29`](../src/ramayana_rag/ingestion/note_writer.py#L29 "NoteWriter.run > for place in [") | `if place not in self._store.places()` | This is why it can be continued |
| N4 | [`bootstrap.py:280`](../src/ramayana_rag/bootstrap.py#L280 "give_way") | `give_way()` | `while … .get("busy")`: questions go first |
| N5 | [`note_writer.py:38`](../src/ramayana_rag/ingestion/note_writer.py#L38 "NoteWriter._write") | `_write()` | The instructions are `NOTES_SYSTEM` in `prompts.py` |
| N6 | [`note_store.py:23`](../src/ramayana_rag/indexing/note_store.py#L23 "usable") | `usable()` | At least one line such as "- fact [3, 5]" |
| N7 | [`note_writer.py:45`](../src/ramayana_rag/ingestion/note_writer.py#L45 "NoteWriter._write > return text if usable(text) else") | `return text if usable(text) else …` | Also after `except ModelFailedError` |
| N8 | [`note_writer.py:32`](../src/ramayana_rag/ingestion/note_writer.py#L32 "NoteWriter.run > if not usable(text):") | `if not usable(text)` | An empty note would count as done |
| N9 | [`note_writer.py:33`](../src/ramayana_rag/ingestion/note_writer.py#L33 "NoteWriter.run > self.unfinished.append(place)") | `self.unfinished.append(place)` | Named at the end |
| N10 | [`note_store.py:45`](../src/ramayana_rag/indexing/note_store.py#L45 "NoteStore.put") | `put()` | Written beside the old file, then exchanged in one step |
| N11 | [`__main__.py:52`](../src/ramayana_rag/__main__.py#L52 "_notes > if writer.unfinished:") | `if writer.unfinished` | Tells which chapters are missing |

## 2.4 Starting the app

The first start after a build also makes the numbers for level 1 of the search: one card for each chapter, and the single facts.

**Two programs are started:**

```mermaid
flowchart TD
    F1["F1 · __main__.py:83<br/>_page()"]:::code
    F2{{"F2 · __main__.py:105<br/>another program on port 8001?"}}:::ask
    taken(["message, nothing is started"]):::stop
    F3{{"F3 · __main__.py:112<br/>is the engine running already?"}}:::ask
    F4["F4 · __main__.py:57<br/>_serve() in a second program"]:::code
    F5["F5 · __main__.py:115<br/>streamlit run page.py"]:::code
    see(["http://localhost:8503"]):::done
    F1 --> F2
    F2 -- yes --> taken
    F2 -- no --> F3
    F3 -- no --> F4 --> F5
    F3 -- yes --> F5 --> see
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| F1 | [`__main__.py:83`](../src/ramayana_rag/__main__.py#L83 "_page") | `_page()` | Also what Cmd+Shift+B starts, through `.vscode/tasks.json` |
| F2 | [`__main__.py:105`](../src/ramayana_rag/__main__.py#L105 "_page > if client.TAKEN in found:") | `if client.TAKEN in found` | `client.problems()` asked who answers there |
| F3 | [`__main__.py:112`](../src/ramayana_rag/__main__.py#L112 "_page > engine = ") | `… if client.NOT_REACHABLE in found else None` | An engine that is already running is used, but only if it was started for the same use: for visitors or private |
| F4 | [`__main__.py:57`](../src/ramayana_rag/__main__.py#L57 "_serve") | `_serve()` | The engine |
| F5 | [`__main__.py:115`](../src/ramayana_rag/__main__.py#L115 "_page > shown = subprocess.Popen(") | `subprocess.run([… "streamlit", "run" …])` | The page; `finally` stops the engine again |

**The engine** puts everything together in `_serve()`:

```mermaid
flowchart TD
    F6["F6 · bootstrap.py:113<br/>build_choice(): begins with Local"]:::code
    F7["F7 · bootstrap.py:195<br/>build_agent(): creates every agent"]:::code
    F8["F8 · bootstrap.py:187<br/>build_search(): loads both small models"]:::code
    F9["F9 · hierarchical.py:68<br/>HierarchicalSearch.__init__()"]:::code
    F10{{"F10 · vector_table.py:33<br/>load_vectors(): saved numbers for these texts?"}}:::ask
    F11["F11 · vector_table.py:35<br/>compute them, about a minute"]:::code
    files[("chapters.npz and facts.npz")]:::store
    F12(["F12 · __main__.py:79<br/>uvicorn.run(): the engine answers on 8001"]):::done
    F6 --> F7 --> F8 --> F9 --> F10
    F10 -- no, or damaged --> F11 --> files --> F12
    F10 -- yes --> F12
    classDef code fill:#e3f1ee,stroke:#0b6b75,color:#12303a
    classDef ask fill:#fbe4dd,stroke:#c8452d,color:#12303a
    classDef model fill:#fde8c0,stroke:#d18a10,color:#12303a
    classDef done fill:#dff0dc,stroke:#3f8f4a,color:#12303a
    classDef stop fill:#eceff1,stroke:#78909c,color:#12303a
    classDef store fill:#e4e9f7,stroke:#4f6bb0,color:#12303a
```

| Step | Line | Function or condition | What happens |
|---|---|---|---|
| F6 | [`bootstrap.py:113`](../src/ramayana_rag/bootstrap.py#L113 "build_choice") | `build_choice()` | Every start begins with the local model |
| F7 | [`bootstrap.py:195`](../src/ramayana_rag/bootstrap.py#L195 "build_agent") | `build_agent()` | **All agents in one place** |
| F8 | [`bootstrap.py:187`](../src/ramayana_rag/bootstrap.py#L187 "build_search") | `build_search()` | Embedding model, reranker and the stores |
| F9 | [`hierarchical.py:68`](../src/ramayana_rag/retrieval/hierarchical.py#L68 "HierarchicalSearch.__init__") | `__init__()` | A card is the title and all facts of a chapter, made by `_card()` |
| F10 | [`vector_table.py:33`](../src/ramayana_rag/indexing/vector_table.py#L33 "load_vectors > if saved is not None:") | `if saved is not None` | `_saved()` compares a fingerprint of the texts |
| F11 | [`vector_table.py:35`](../src/ramayana_rag/indexing/vector_table.py#L35 "load_vectors > order = ") | the loop below this line | Only after a new build or new notes |
| F12 | [`__main__.py:79`](../src/ramayana_rag/__main__.py#L79 "_serve > uvicorn.run(") | `uvicorn.run(app, …)` | Ready for questions |

---

# Numbers worth knowing

The limits that decide how much is read and written:

| Limit | Line | Value |
|---|---|---|
| Rounds of the search | [`orchestrator.py:24`](../src/ramayana_rag/agents/orchestrator.py#L24 "MOST_ROUNDS") | 2 |
| Chapters that are weighed | [`hierarchical.py:18`](../src/ramayana_rag/retrieval/hierarchical.py#L18 "CHAPTERS_WEIGHED") | 40 |
| Words read for an answer | [`settings.py:31`](../src/ramayana_rag/config/settings.py#L31 "evidence_words") | 8,000 |
| Words read from one chapter | [`settings.py:32`](../src/ramayana_rag/config/settings.py#L32 "chapter_words") | 1,200 |
| Points in an answer | [`prompts.py:24`](../src/ramayana_rag/reasoning/prompts.py#L24 "MOST_POINTS") | 8 |
| Paragraphs marked for feelings | [`feeling.py:9`](../src/ramayana_rag/agents/feeling.py#L9 "MOST_MARKED") | 8 |
| Paragraphs marked for teachings | [`wisdom.py:8`](../src/ramayana_rag/agents/wisdom.py#L8 "MOST_MARKED") | 5 |
| Words in a section | [`settings.py:34`](../src/ramayana_rag/config/settings.py#L34 "section_words") | 200, a new one every 120 |
| Letters in a question | [`settings.py:15`](../src/ramayana_rag/config/settings.py#L15 "LONGEST_QUESTION") | 2,000 |

# Questions that may come up

| Question | Where the answer stands |
|---|---|
| How often is the language model called? | Once for a new question: [`answerer.py:79`](../src/ramayana_rag/reasoning/answerer.py#L79 "Answerer._try > with closing("). Once more for a picture ([`picture.py:47`](../src/ramayana_rag/agents/picture.py#L47 "PictureAgent.run > reply = ")), for a follow-up ([`conversation.py:49`](../src/ramayana_rag/reasoning/conversation.py#L49 "Rewriter.rewrite")), or when it repeats itself ([`answerer.py:70`](../src/ramayana_rag/reasoning/answerer.py#L70 "Answerer._points > yield from self._try(self._steadier")) |
| Who decides what happens next? | The code, not the model: [`orchestrator.py:43`](../src/ramayana_rag/agents/orchestrator.py#L43 "Orchestrator.stream") |
| How do the agents share their results? | Over the board: [`board.py:11`](../src/ramayana_rag/agents/board.py#L11 "Board") |
| What stops an invented source? | [`citations.py:85`](../src/ramayana_rag/reasoning/citations.py#L85 "drop_unknown") and [`checker.py:99`](../src/ramayana_rag/agents/checker.py#L99 "CheckerAgent._check > if (not part or part in _SOURCED) and not") |
| What stops an invented quotation? | [`citations.py:162`](../src/ramayana_rag/reasoning/citations.py#L162 "_settle_sentence") |
| When does something leave the computer? | Only after switching to OpenAI or Cloudflare: [`openai_client.py:79`](../src/ramayana_rag/llm/openai_client.py#L79 "OpenAIChatModel._reply"). The switch moves only after a test: [`model_choice.py:31`](../src/ramayana_rag/llm/model_choice.py#L31 "ModelChoice.choose") |
| What is not checked? | Whether a fact says the same as its paragraph. The code proves that the source exists and that quotations are real, but the meaning of a sentence has to be read. See *Known weaknesses* in the [design](design.md) |

---

**When the code changes,** the line numbers are put right by `python docs/walkthrough_lines.py`. The automatic tests notice when that was forgotten.
