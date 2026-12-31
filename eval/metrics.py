"""Evaluation metrics and the run loop; every judgement is made by the local judge model."""
import json  # reads the gold file, parses verdicts, writes results
import time  # clock for per-question timing
import re  # splits citation ids and detects refusal wording
from datetime import datetime  # timestamp for the results file name
from pathlib import Path  # path handling for gold and results
from typing import Callable  # type of the passage lookup and recovery step
import httpx  # HTTP failures from the model server
from ramayana_rag.reasoning.citations import cited_sentences, extract_citations, phrases_in, quotes_for  # code-based quote checks
from ramayana_rag.llm.errors import LLMUnavailableError  # raised when the model server is unreachable  # type of the passage lookup

CITATION = re.compile(r"^(.+ \d+):(\d+)(?:-(\d+))?$")  # 'Kanda 3:4' or the range form 'Kanda 3:4-6'
REFUSAL = re.compile(r"does not cover|not covered|not (?:found )?in the text", re.IGNORECASE)  # wording meaning the text lacks the answer

CORRECT_PROMPT = (  # judge instruction for answer correctness
    "You compare an answer with a reference answer. Say yes only if the answer states the same "  # task
    "facts as the reference; extra detail is fine, a contradiction or a missing key fact is not. "  # strictness
    'Reply as JSON: {"verdict": "yes"} or {"verdict": "no"}.'  # output format
)


def load_gold(path: Path) -> list[dict]:  # reads the gold questions
    """Return the list of gold entries from a json file."""
    return json.loads(Path(path).read_text(encoding="utf-8"))  # the file is a json list


def ask_verdict(judge, instruction: str, body: str) -> bool:  # one judge call
    """Return True when the judge model answers yes."""
    messages = [{"role": "system", "content": instruction}, {"role": "user", "content": body}]  # instruction then material
    reply = judge.chat("judge", messages, True)  # JSON-mode call on the judge role
    try:  # the verdict should be JSON
        return str(json.loads(reply)["verdict"]).strip().lower() == "yes"  # compare the flag
    except (json.JSONDecodeError, KeyError, TypeError):  # not the expected JSON
        return reply.strip().strip('."').lower().startswith("yes")  # accept a plain yes


def judge_correct(judge, question: str, reference: str, answer: str) -> bool:  # correctness metric
    """Return True when the answer matches the reference answer."""
    body = f"Question: {question}\nReference answer: {reference}\nAnswer: {answer}"  # material for the judge
    return ask_verdict(judge, CORRECT_PROMPT, body)  # yes or no


def passage_text(lookup: Callable[[str], str | None], citation: str) -> str | None:  # resolves one cited id
    """Return the cited paragraph text, joining the paragraphs of a range id; None when unknown."""
    match = CITATION.match(citation)  # split sarga id and paragraph numbers
    if match is None:  # not shaped like an id
        return None  # nothing to look up
    first = int(match.group(2))  # first paragraph number
    last = int(match.group(3) or first)  # last paragraph number, same as first for a single id
    parts = [lookup(f"{match.group(1)}:{n}") for n in range(first, last + 1)]  # each paragraph of the span
    return None if any(p is None for p in parts) else "\n\n".join(parts)  # unknown if any part is missing


def citation_supported(answer, citation: str, lookup: Callable[[str], str | None]) -> bool:  # citation support metric, no model call
    """Return True when the paragraph exists and every quote beside the citation is in a paragraph cited in the same sentence."""
    if passage_text(lookup, citation) is None:  # unknown id
        return False  # cannot be supported
    for sentence in cited_sentences(answer.text, citation):  # each sentence that uses the citation
        texts = [passage_text(lookup, other) for other in extract_citations(sentence)]  # paragraphs cited together share the quotes
        if not phrases_in(quotes_for(sentence, citation), "\n".join(text for text in texts if text)):  # a quote is in none of them
            return False  # not supported
    return True  # no quotes means the existing paragraph is enough


def said_not_in_text(answer) -> bool:  # not-in-text metric
    """Return True when the answer declines, with no citations."""
    return not answer.citations and bool(REFUSAL.search(answer.text))  # a refusal that cites nothing


def fraction(done: int, total: int) -> float | None:  # rate helper
    """Return done/total, or None when nothing was counted."""
    return done / total if total else None  # no division by zero


def score_entry(entry: dict, agent, judge, lookup: Callable[[str], str | None], thoughtful: bool = False) -> dict:  # score one question
    """Answer one gold question and return its saved row."""
    answer = agent.answer(entry["question"], thoughtful=thoughtful)  # the system under test
    row = {"question": entry["question"], "type": entry.get("type", "unknown"), "answer": answer.text, "citations": answer.citations}  # saved row
    if entry.get("expect_not_in_text"):  # the text should not cover it
        row["not_in_text_ok"] = said_not_in_text(answer)  # did the system decline
    else:  # a normal question
        row["correct"] = judge_correct(judge, entry["question"], entry["reference_answer"], answer.text)  # compare with the reference
        row["citation_support"] = {}  # per-citation verdicts
        for citation in answer.citations:  # each cited passage id
            row["citation_support"][citation] = citation_supported(answer, citation, lookup)  # code check, unknown ids count as unsupported
    return row  # the scored row


def summarise(rows: list[dict], judge_model: str) -> dict:  # totals from the saved rows
    """Return the rates and per-type counts for all finished rows."""
    counts = {}  # per-type totals
    answerable = right = cited_all = cited_ok = refused_all = refused_ok = errors = 0  # running totals
    for row in rows:  # every finished question
        kind = counts.setdefault(row["type"], {"total": 0, "correct": 0})  # counts for this type
        kind["total"] += 1  # one more question of this type
        if "error" in row:  # a question that could not be finished
            errors += 1  # count it, but it is neither right nor wrong
        elif "not_in_text_ok" in row:  # a not-in-text question
            refused_all += 1  # one more such question
            refused_ok += row["not_in_text_ok"]  # count a correct refusal
            kind["correct"] += row["not_in_text_ok"]  # type count of right behaviour
        else:  # a normal question
            answerable += 1  # one more answerable question
            right += row["correct"]  # count a correct answer
            kind["correct"] += row["correct"]  # type count of right answers
            cited_all += len(row["citation_support"])  # citations checked
            cited_ok += sum(row["citation_support"].values())  # citations that held up
    return {  # the summary
        "judge_model": judge_model,  # the judge is the generator model, a known weakness
        "correct_rate": fraction(right, answerable), "correct_counts": [right, answerable],  # share of right answers
        "citation_support_rate": fraction(cited_ok, cited_all), "citation_counts": [cited_ok, cited_all],  # share of supported citations
        "not_in_text_accuracy": fraction(refused_ok, refused_all), "not_in_text_counts": [refused_ok, refused_all],  # share of correct refusals
        "errors": errors,  # questions that could not be finished
        "counts": counts, "rows": rows,  # per-type counts and detail
    }


def load_rows(path: Path) -> list[dict]:  # rows saved by an earlier, interrupted run
    """Return the finished rows from a progress file, or none if it is missing; failed questions are left out, so that they are asked again."""
    if not path.exists():  # nothing saved yet
        return []  # start from scratch
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line.strip()]  # one row per line
    return [row for row in rows if "error" not in row]  # without those that failed


def run(gold_path, out_dir, agent, judge, lookup: Callable[[str], str | None], judge_model: str,  # the evaluation loop inputs
        recover: Callable[[], None] | None = None, resume_from: Path | None = None, attempts: int = 3,  # optional recovery, resume and retry settings
        scorer: Callable[[int, dict], dict] | None = None) -> dict:  # optional scorer that runs one question in isolation
    """Score every gold question, saving each one as it finishes, and return the summary."""
    out = Path(out_dir)  # results folder
    out.mkdir(parents=True, exist_ok=True)  # create it on first run
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")  # unique, sortable name for a new run
    live_path = Path(resume_from) if resume_from else out / f"{stamp}.jsonl"  # the progress file, reused when resuming
    rows = load_rows(live_path)  # questions already finished by an earlier run
    finished = {row["question"] for row in rows}  # their question texts, to skip them
    questions = load_gold(gold_path)  # all gold entries
    for number, entry in enumerate(questions, 1):  # each gold question
        if entry["question"] in finished:  # already saved by an earlier run
            continue  # do not ask it again
        row, last_error = None, None  # the result for this question
        for attempt in range(1, attempts + 1):  # retry when the model server stalls or fails
            started = time.perf_counter()  # clock for this attempt
            try:  # the server may fail for a moment
                if scorer is not None:  # isolated scoring, one process per question
                    row = scorer(number - 1, entry)  # score the question in its own process
                else:  # scoring in this process
                    row = score_entry(entry, agent, judge, lookup)  # score the question
                row["seconds"] = round(time.perf_counter() - started, 1)  # time spent
                break  # success, leave the retry loop
            except Exception as error:  # any failure, including a timed-out isolated run
                last_error = str(error)  # remember why
                print(f"  attempt {attempt} failed: {last_error[:120]}", flush=True)  # show the failure
                if recover is not None:  # restart the model server before retrying
                    recover()  # e.g. restart Ollama
        if row is None:  # every attempt failed
            row = {"question": entry["question"], "type": entry.get("type", "unknown"), "error": last_error}  # record the failure and move on
        rows.append(row)  # keep the row
        with live_path.open("a", encoding="utf-8") as handle:  # append the finished row now
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")  # one JSON line per question
        so_far = summarise(rows, judge_model)  # totals up to this question
        verdict = "ERR" if "error" in row else ("OK " if row.get("correct", row.get("not_in_text_ok")) else "BAD")  # right, wrong or failed
        print(f"[{number}/{len(questions)}] {row['type']:<12} {verdict} {row.get('seconds', 0):6.1f}s  "  # progress line
              f"| correct {so_far['correct_counts'][0]}/{so_far['correct_counts'][1]}  "  # running correct answers
              f"citations {so_far['citation_counts'][0]}/{so_far['citation_counts'][1]}  "  # running supported citations
              f"not-in-text {so_far['not_in_text_counts'][0]}/{so_far['not_in_text_counts'][1]}", flush=True)  # running refusals
    result = summarise(rows, judge_model)  # final totals
    (out / f"{stamp}-summary.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")  # save the summary
    return result  # also hand it back
