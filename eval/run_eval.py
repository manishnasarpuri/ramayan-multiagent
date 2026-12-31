"""Offline evaluation entry point: python eval/run_eval.py [--gold PATH ...] [--thoughtful] [--out DIR] [--resume FILE].

Each question is scored in its own child process with a time limit. A child that hangs is killed,
the local model server is restarted, and the question is retried. Finished rows are saved as they go.
"""
import argparse  # command line options
import json  # read and write one scored row
import subprocess  # run one question in a child process
import sys  # import path and exit code
import tempfile  # temporary file for a child's row
import time  # pause after a restart
from pathlib import Path  # path handling

ROOT = Path(__file__).resolve().parents[1]  # project root
sys.path[:0] = [str(ROOT), str(ROOT / "src")]  # make 'eval' and the package importable when run as a script
QUESTION_TIME_LIMIT = 300  # seconds one question may take before it is killed
QUESTION_ATTEMPTS = 3  # tries for one question before it is recorded as an error


def restart_ollama() -> None:  # recovery step used when the model server stalls
    """Restart the local Ollama service and give it a moment to come back."""
    subprocess.run(["brew", "services", "restart", "ollama"], check=False)  # restart the service, a failed restart is tolerated here
    time.sleep(10)  # let the server start listening again


def score_one_question(index: int, gold_path: Path, row_path: Path, thoughtful: bool) -> None:  # child mode: score one question
    """Build the real system, score one gold question and write its row to a file."""
    from eval import metrics  # scoring helpers
    from ramayana_rag.bootstrap import build_agent, build_passage_lookup  # composition root
    from ramayana_rag.config.settings import get_settings  # shared configuration
    from ramayana_rag.llm.ollama_client import OllamaChatModel, httpx_post  # judge client, same model as the generator
    settings = get_settings()  # models, paths and limits
    judge = OllamaChatModel(httpx_post, settings.generator_model, settings.judge_model, settings.ollama_url, settings.ollama_context_tokens)  # judge role
    entry = metrics.load_gold(gold_path)[index]  # the one question this child scores
    started = time.perf_counter()  # clock for this question
    row = metrics.score_entry(entry, build_agent(settings), judge, build_passage_lookup(settings), thoughtful)  # score it
    row["seconds"] = round(time.perf_counter() - started, 1)  # time spent
    row_path.write_text(json.dumps(row, ensure_ascii=False), encoding="utf-8")  # hand the row back to the parent


def make_isolated_scorer(gold_path: Path, thoughtful: bool):  # parent mode: one child process per question
    """Return a scorer that runs each question in a child process with a time limit and retries."""
    def scorer(index: int, entry: dict) -> dict:  # score the question at this position
        last_error = "no attempt made"  # why the last attempt failed
        for attempt in range(1, QUESTION_ATTEMPTS + 1):  # bounded retries
            with tempfile.TemporaryDirectory() as folder:  # private folder for this attempt's row
                row_path = Path(folder) / "row.json"  # where the child writes its row
                command = [sys.executable, str(Path(__file__).resolve()), "--gold", str(gold_path),  # run this same file as a child
                           "--score-one", str(index), "--row-file", str(row_path), *(["--thoughtful"] if thoughtful else [])]  # the question and where to write the row
                try:  # the child may hang
                    completed = subprocess.run(command, timeout=QUESTION_TIME_LIMIT, capture_output=True, text=True)  # run with a time limit
                    if completed.returncode == 0 and row_path.exists():  # the child finished and wrote its row
                        return json.loads(row_path.read_text(encoding="utf-8"))  # the scored row
                    last_error = (completed.stderr or "child exited without a row")[-300:]  # keep the end of the error
                except subprocess.TimeoutExpired:  # the child hung past its time limit
                    last_error = f"no answer within {QUESTION_TIME_LIMIT} seconds"  # the child is already killed by subprocess
                print(f"  attempt {attempt} failed: {last_error[:160]}", flush=True)  # show the failure
                restart_ollama()  # restart the model server before retrying
        raise RuntimeError(last_error)  # every attempt failed, the caller records it
    return scorer  # hand the scoring function to the run loop


def main(argv=None) -> int:  # the command
    """Run the evaluation, or score one question when started as a child."""
    parser = argparse.ArgumentParser(description="Evaluate the Ramayana RAG system")  # option parser
    parser.add_argument("--gold", type=Path, nargs="+", default=[ROOT / "data/eval" / f"{name}.json" for name in ("gold", "holdout", "unseen")], help="files of questions; all 138 when left out")  # questions with reference answers
    parser.add_argument("--thoughtful", action="store_true", help="ask for thoughtful answers, the usual form in the app, and not for plain lists")  # the form of the answers
    parser.add_argument("--out", type=Path, default=ROOT / "data/eval/results")  # results folder, local only
    parser.add_argument("--resume", type=Path, default=None, help="progress file of an interrupted run; finished questions are skipped")  # continue a run
    parser.add_argument("--score-one", type=int, default=None, help="child mode: score the gold question at this position")  # internal
    parser.add_argument("--row-file", type=Path, default=None, help="child mode: where to write the scored row")  # internal
    args = parser.parse_args(argv)  # read the options
    if args.score_one is not None:  # child process for one question
        score_one_question(args.score_one, args.gold[0], args.row_file, args.thoughtful)  # score it and exit
        return 0  # success
    from eval import metrics  # the run loop
    from ramayana_rag.config.settings import get_settings  # shared configuration
    settings = get_settings()  # models, paths and limits
    if args.resume and len(args.gold) > 1:  # a progress file belongs to one file of questions
        parser.error("--resume needs --gold with the one file that the progress file belongs to")  # stops here
    right = asked = 0  # over all files
    for gold in args.gold:  # one after the other
        result = metrics.run(gold, args.out, None, None, None, settings.judge_model,  # no in-process agent: each question runs in a child
                             recover=restart_ollama, resume_from=args.resume,  # restart on failure, resume an earlier run
                             scorer=make_isolated_scorer(gold, args.thoughtful))  # score each question in its own process
        right, asked = right + result["correct_counts"][0], asked + result["correct_counts"][1]  # add them up
        print(gold.name)  # which questions
        for name in ("correct_rate", "citation_support_rate", "not_in_text_accuracy"):  # the three headline rates
            print(f"  {name}: {result.get(name)}")  # show each one
    print(f"correct in all files: {right} of {asked}")  # judged by the model, so only a hint
    return 0  # success


if __name__ == "__main__":  # run as a script
    sys.exit(main())  # pass the exit code on
