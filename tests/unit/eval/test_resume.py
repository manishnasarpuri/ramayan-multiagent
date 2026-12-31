"""Tests for retry, recovery and resume in the evaluation loop (invented data only)."""
import json  # write and read the progress file
from dataclasses import dataclass, field  # small fake answer type
from pathlib import Path  # temporary folders

import pytest  # test runner helpers

from eval import metrics  # the module under test
from ramayana_rag.llm.errors import LLMUnavailableError  # the error the recovery step reacts to


@dataclass  # plain record for the fake answer
class FakeAnswer:  # the shape the loop reads from an answer
    text: str  # the answer text
    citations: list = field(default_factory=list)  # cited ids
    rounds: int = 1  # retrieval rounds used


class FlakyAgent:  # fails the first call for one question, then answers
    def __init__(self, fail_first: set):  # questions that fail once
        self.fail_first = set(fail_first)  # remaining one-time failures
        self.calls = []  # every question asked

    def answer(self, question: str, thoughtful: bool = False):  # the system under test
        self.calls.append(question)  # record the call
        if question in self.fail_first:  # a one-time stall
            self.fail_first.discard(question)  # the next attempt succeeds
            raise LLMUnavailableError("stalled")  # simulate the server failing
        return FakeAnswer(text="The text does not cover this.")  # an answer that declines


class YesJudge:  # the judge always says yes
    def chat(self, role, messages, json_mode):  # one judge call
        return json.dumps({"verdict": "yes"})  # always a yes


def write_gold(path: Path):  # two invented not-in-text questions
    entries = [  # the gold file content
        {"question": "Question one?", "type": "factual", "reference_answer": "n/a", "supporting_passage_ids": [], "expect_not_in_text": True},  # first
        {"question": "Question two?", "type": "factual", "reference_answer": "n/a", "supporting_passage_ids": [], "expect_not_in_text": True},  # second
    ]
    path.write_text(json.dumps(entries), encoding="utf-8")  # save the gold file


def test_stalled_question_is_retried_after_recovery(tmp_path):  # the retry path
    gold = tmp_path / "gold.json"  # gold file
    write_gold(gold)  # invented questions
    agent = FlakyAgent({"Question one?"})  # the first question stalls once
    recoveries = []  # recovery calls
    result = metrics.run(gold, tmp_path / "out", agent, YesJudge(), lambda c: None, "judge-model",  # run inputs
                         recover=lambda: recoveries.append(1))  # run with a recovery step
    assert len(recoveries) == 1  # recovery ran once
    assert result["errors"] == 0  # the retry succeeded
    assert agent.calls.count("Question one?") == 2  # asked twice


def test_question_that_keeps_failing_is_recorded_and_skipped(tmp_path):  # gives up after the attempts
    """A question that never succeeds is recorded as an error, and the run carries on."""
    gold = tmp_path / "gold.json"  # gold file
    write_gold(gold)  # invented questions

    class AlwaysFails(FlakyAgent):  # a server that never recovers for one question
        """Fails every time for the first question and answers the second."""
        def answer(self, question, thoughtful=False):  # the system under test
            if question == "Question one?":  # the bad question
                raise LLMUnavailableError("down")  # always fails
            return super().answer(question, thoughtful)  # the good question works

    result = metrics.run(gold, tmp_path / "out", AlwaysFails(set()), YesJudge(), lambda c: None, "judge-model", attempts=2)  # two attempts only
    assert result["errors"] == 1  # the failed question is counted as an error
    assert result["not_in_text_counts"] == [1, 1]  # the other question still counted


def test_resume_skips_questions_already_saved(tmp_path):  # resuming an interrupted run
    gold = tmp_path / "gold.json"  # gold file
    write_gold(gold)  # invented questions
    progress = tmp_path / "progress.jsonl"  # the earlier run's progress file
    saved = {"question": "Question one?", "type": "factual", "answer": "x", "citations": [], "not_in_text_ok": True}  # finished earlier
    progress.write_text(json.dumps(saved) + "\n", encoding="utf-8")  # save it as the earlier run did
    agent = FlakyAgent(set())  # no failures this time
    result = metrics.run(gold, tmp_path / "out", agent, YesJudge(), lambda c: None, "judge-model", resume_from=progress)  # resume
    assert agent.calls == ["Question two?"]  # only the unfinished question is asked
    assert len(result["rows"]) == 2  # both questions appear in the summary


def test_resume_asks_failed_questions_again(tmp_path):  # the model was not running
    gold = tmp_path / "gold.json"  # gold file
    write_gold(gold)  # invented questions
    progress = tmp_path / "progress.jsonl"  # the earlier run's progress file
    progress.write_text(json.dumps({"question": "Question one?", "type": "factual", "error": "server down"}) + "\n", encoding="utf-8")  # it failed
    agent = FlakyAgent(set())  # no failures this time
    result = metrics.run(gold, tmp_path / "out", agent, YesJudge(), lambda c: None, "judge-model", resume_from=progress)  # resume
    assert agent.calls == ["Question one?", "Question two?"] and result["errors"] == 0 and len(result["rows"]) == 2  # asked again, and counted once
    assert len(metrics.load_rows(progress)) == 2  # another resume finds both


def test_all_questions_are_asked_by_default(tmp_path, monkeypatch):  # as the README says
    from eval import run_eval  # the command
    asked = []  # files and the form of the answer
    monkeypatch.setattr(run_eval, "make_isolated_scorer", lambda gold, thoughtful: (gold.name, thoughtful))  # no model
    monkeypatch.setattr(metrics, "run", lambda gold, *rest, scorer, **more: asked.append(scorer) or {"rows": [], "correct_counts": [0, 0]})  # nothing is asked
    assert run_eval.main(["--out", str(tmp_path), "--thoughtful"]) == 0  # the whole command
    assert asked == [("gold.json", True), ("holdout.json", True), ("unseen.json", True)]  # three files, in the usual form of the app
    with pytest.raises(SystemExit):  # one progress file belongs to one file of questions
        run_eval.main(["--resume", "x.jsonl"])  # which one is not clear
