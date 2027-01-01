# Security and many users at once

How the app protects itself when others can reach it, compared with the two lists of [OWASP](https://owasp.org): the [Top 10 for web applications, 2025](https://owasp.org/Top10/2025/) and the [Top 10 for applications with language models, 2025](https://genai.owasp.org/llm-top-10/).

**What this is not:** a promise that nothing can happen. The lists name the ten most common kinds of weaknesses, and we checked the app against each of them ourselves. No outside expert has tested it, and it has not run on a real host yet.

Most of this works in **internet mode** (`RAG_HOSTED=1`). On your own computer only you can open the app, so there is no code and no daily limit; the waiting line, the circuit breakers and the cleaning of answers always work.

## OWASP Top 10 for web applications

| Kind | In this app | Left for the host or the owner |
|---|---|---|
| **A01 Broken access control** | nothing is drawn or loaded before a valid personal code; removed people are out at their next click, also in an open chapter window; the engine answers only on the computer itself; other websites cannot connect to an open page | |
| **A02 Security misconfiguration** | internet mode does not start without codes, with changed files, or with an engine that was started for private use; no error details; security headers; the engine's description and the server's figures are not shown | https |
| **A03 Software supply chain** | exact versions; 160 packages compared with osv.dev on 2027-01-01; the two packages with critical weaknesses are not installed on a host | compare again before every upload, also the packages Linux adds |
| **A04 Cryptographic failures** | codes of about 99 bits, only fingerprints are kept; no key in the project, its history or the logs | https, the host's secret store |
| **A05 Injection** | HTML, scripts, links and hidden signs are taken out of the model's text and switched off on the page; no database language; programs get text as input, never as a command | |
| **A06 Insecure design** | limits, a waiting line, circuit breakers, only JPEG and PNG, no gigantic pictures, no voices for visitors | |
| **A07 Authentication failures** | codes made by chance instead of chosen passwords; wrong codes slow down and are noted; sign-out after an hour without a click | two-step sign-in for the host account |
| **A08 Software and data integrity** | every packed file has a fingerprint that is checked at the start; a host reads only plain text and numbers, no files that could run something | |
| **A09 Logging and alerting** | a journal of sign-ins, wrong codes, limits and failures, without questions, codes or answers | somebody has to read it; there is no alarm by itself |
| **A10 Exceptional conditions** | every failure becomes a plain sentence; a full disk opens no door; a crashed engine is started again, up to five times in ten minutes | |

## OWASP Top 10 for applications with language models

| Kind | In this app |
|---|---|
| **LLM01 Prompt injection** | tried with the real model, see below; the model has no tools, so it can do nothing but write |
| **LLM02 Sensitive information** | the model sees only the book and the question; visitors' questions are not logged; OpenAI is off for visitors. Cloudflare writes for them only when the owner sets `RAG_WRITER=cloudflare`; the page then says so before they ask |
| **LLM03 Supply chain** | known models with fixed names, already downloaded |
| **LLM04 Poisoned data or models** | one book from one address, checked when it is downloaded; visitors cannot add anything |
| **LLM05 Improper output handling** | cleaned in `reasoning/plain_words.py`, hidden signs first, until nothing more is found; shown as text, never as a program |
| **LLM06 Excessive agency** | the order of the work is fixed in code; the model decides nothing |
| **LLM07 Leaking instructions** | not revealed in two tries; they hold no secret |
| **LLM08 Weaknesses of vectors** | one book for everybody, so nobody can see what belongs to somebody else |
| **LLM09 Misinformation** | every line needs a source, quotations are compared with the book; **mistakes remain:** 4 of 20 answers had a wrong statement in an earlier test |
| **LLM10 Unbounded consumption** | all the limits below |

## Limits

| Limit | Value | Setting |
|---|---|---|
| Questions of one person | 4 a minute, 30 a day, one at a time | `RAG_QUESTIONS_PER_MINUTE`, `RAG_DAILY_QUESTIONS` |
| The same with Cloudflare | 10 a day for a person, 40 for everybody, because its free amount is enough for about 40 to 55 | `RAG_WRITER` |
| Questions of everybody | 150 a day | `RAG_DAILY_TOTAL` |
| Questions in the app at the same time | 8, the waiting ones included | `RAG_LONGEST_LINE` |
| Time for one question | 10 minutes | `RAG_LONGEST_ANSWER` |
| Clicks of one person | 240 a minute | `door.py` |
| One internet address | 1,500 requests, 80 new pages and 60 uploads a minute; 40 open pages | `shield.py` |
| Open pages of everybody | 120 | `shield.py` |
| Wrong codes of one address | 10 in ten minutes, then slower and noted; a right code always opens, so nobody can lock others out | `door.py` |

A class in one room shares one internet address, so these limits must not be too small. Behind a host's own server, set `RAG_PROXIES` to the number of its servers; otherwise all visitors look like one address.

## Many users at once

There is one graphics chip, so **one question is answered at a time**, in the order they arrive. The others see how many are ahead of them. When eight are in the app, the next reader is told at once to come back later. More people at the same time would need more chips.

**Circuit breaker** (`resilience/breaker.py`): after three failures in a row a service is left alone, then tried with a single request. Without it every reader would wait for the same failure.

| Service | Left alone for | Code |
|---|---|---|
| Ollama, OpenAI, Cloudflare | 30 seconds each | `llm/guarded.py` |
| The engine, asked by the page | 5 seconds | `streamlit_app/client.py` |

A reader who clicks Stop does not count as a failure. The download of the book has no breaker: it happens once and changes nothing when it fails.

## What was tried, 2027-01-01

| Test | Result |
|---|---|
| 8, 50 and 200 readers ask at the same moment (real engine, pretended model) | 8 answers each time, everybody got their own; the others refused after at most 0.44 s; nothing left in the line |
| Three real questions at once, one in Hindi | answered in order after 53, 82 and 163 s |
| Engine killed while running | back after 13 s, the page stayed usable |
| Model that does not answer, waiting time set to 2 s | three failures of 2 s each, then a refusal at once |
| 700 requests in a few seconds, limit then 600 | about 600 passed, the rest refused, free again after a minute |
| Connection from another website, 27 MB upload, hidden figures | refused |
| Six questions and pictures that try to break the rules | five refused; one made the model write a script and a picture link behind every line, now taken out |

A second review on the same day read all the new code and found no serious weakness, but three small gaps, now closed: an open chapter window did not notice that a visitor had been removed; internet mode used an engine that had been started for private use; and a link broken up by a hidden sign came through the cleaning. Each has a test. The first two were also tried in the running app.

**Not tried:** many real people on a real host, an attack from many addresses at once (that is the host's work), and a test by somebody who earns a living with it.
