"""Tests for the evaluation harness, using invented questions and fake collaborators."""
import json  # writes the fixture gold file and reads the results file
import subprocess  # starts a fresh interpreter for the import check
import sys  # path of the running interpreter
from pathlib import Path  # path type of the temp folders

from eval import metrics  # the module under test
from ramayana_rag.domain.models import Answer  # the record an agent returns

GOLD = [  # three invented questions, no book text
    {"question": "Who owns the red cup?", "type": "fact", "reference_answer": "Anu owns it.",  # first entry
     "supporting_passage_ids": ["Test 1:1"], "expect_not_in_text": False},  # first entry done
    {"question": "Where is the blue box?", "type": "fact", "reference_answer": "On the shelf.",  # second entry
     "supporting_passage_ids": ["Test 1:2"], "expect_not_in_text": False},  # second entry done
    {"question": "Who flew to the moon?", "type": "absent", "reference_answer": "",  # third entry
     "supporting_passage_ids": [], "expect_not_in_text": True},  # third entry done
]
PASSAGES = {"Test 1:1": "Anu owns the red cup.", "Test 1:2": "The blue box sits on a table."}  # invented paragraphs


class FakeAgent:  # stands in for ReasoningAgent
    """Returns a canned Answer per question."""

    def answer(self, question: str, kanda=None, thoughtful=False) -> Answer:  # same call shape as the real agent
        """Return a cited answer, a cited wrong answer, or a refusal."""
        if "cup" in question:  # first question
            return Answer("Anu owns it [Test 1:1].", ["Test 1:1"], 1, [], None, [])  # correct and supported
        if "box" in question:  # second question
            return Answer('It is "on the roof" [Test 1:2].', ["Test 1:2"], 1, [], None, [])  # wrong, and its quote is not in the paragraph
        return Answer("The text does not cover this question, so there is nothing to cite.", [], 1, [], None, [])  # refusal


class FakeJudge:  # stands in for the ChatModel judge role
    """Says yes when the answer text mentions the expected word."""

    def __init__(self):  # no state needed beyond a call log
        self.calls = []  # every prompt received

    def chat(self, role: str, messages: list[dict], json_mode: bool) -> str:  # same signature as the protocol
        """Reply with a JSON verdict based on the prompt content."""
        self.calls.append(role)  # record the role used
        prompt = messages[-1]["content"]  # the user prompt
        return json.dumps({"verdict": "no" if "roof" in prompt else "yes"})  # the invented wrong answer fails


def write_gold(folder: Path) -> Path:  # helper
    """Write the fixture gold file and return its path."""
    path = folder / "gold.json"  # fixture location
    path.write_text(json.dumps(GOLD), encoding="utf-8")  # save the three entries
    return path  # handed to run()


def run_fixture(tmp_path: Path) -> dict:  # helper
    """Run the harness on the fixture."""
    return metrics.run(write_gold(tmp_path), tmp_path / "out", FakeAgent(), FakeJudge(), PASSAGES.get, "fake-judge")  # all fakes


def test_metrics_are_fractions(tmp_path):  # rates are fractions of counted items
    """Each rate is a number between 0 and 1 with the expected value."""
    result = run_fixture(tmp_path)  # one run
    assert result["correct_rate"] == 0.5  # one of the two answerable questions is right
    assert result["citation_support_rate"] == 0.5  # one of two citations supported
    assert result["not_in_text_accuracy"] == 1.0  # the single absent question was refused
    assert result["counts"]["fact"]["total"] == 2  # per-type counts are kept
    assert result["counts"]["absent"]["total"] == 1  # per-type counts are kept


def test_citation_support_makes_no_judge_calls(tmp_path):  # support is checked in code
    judge = FakeJudge()  # records every call
    metrics.run(write_gold(tmp_path), tmp_path / "out", FakeAgent(), judge, PASSAGES.get, "fake-judge")  # one run
    assert judge.calls == ["judge", "judge"]  # only the two correctness calls


def test_citation_support_uses_quote_matching():  # quotes decide support
    lookup = {"Test 1:1": "Anu owns the red cup."}.get  # one paragraph
    good = Answer('She has "the red cup" [Test 1:1].', ["Test 1:1"], 1, [], None, [])  # quote present
    bad = Answer('She has "a green hat" [Test 1:1].', ["Test 1:1"], 1, [], None, [])  # quote absent
    plain = Answer("She has it [Test 1:1].", ["Test 1:1"], 1, [], None, [])  # no quotes
    ghost = Answer("She has it [Test 9:9].", ["Test 9:9"], 1, [], None, [])  # paragraph missing
    assert metrics.citation_supported(good, "Test 1:1", lookup) is True  # quote found
    assert metrics.citation_supported(bad, "Test 1:1", lookup) is False  # quote not found
    assert metrics.citation_supported(plain, "Test 1:1", lookup) is True  # no quotes, paragraph exists
    assert metrics.citation_supported(ghost, "Test 9:9", lookup) is False  # unknown paragraph


def test_run_writes_results_file(tmp_path):  # results are saved
    """A timestamped json file holds the result, the judge name and per-question rows."""
    result = run_fixture(tmp_path)  # one run
    files = list((tmp_path / "out").glob("*.json"))  # saved files
    assert len(files) == 1  # exactly one results file
    saved = json.loads(files[0].read_text(encoding="utf-8"))  # read it back
    assert saved["judge_model"] == "fake-judge"  # the judge name is recorded
    assert len(saved["rows"]) == 3  # one row per question
    assert saved["correct_rate"] == result["correct_rate"]  # same numbers as returned


def test_eval_does_not_import_api():  # layering rule
    """Importing the harness must not load the web layer."""
    code = "import sys, eval.metrics; print(any(m.startswith('ramayana_rag.api') for m in sys.modules))"  # probe script
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)  # fresh interpreter
    assert out.stdout.strip() == "False"  # no api module was loaded


def test_quote_may_be_in_any_paragraph_cited_in_its_sentence():  # two citations, one quote
    """A quote counts when one of the paragraphs cited beside it holds it, and fails when none does."""
    paragraphs = {"Test 1:1": "The river rose.", "Test 1:2": "The hill was green."}  # invented text
    both = Answer('It says "the river rose" [Test 1:1][Test 1:2].', [], 1, [])  # quote is in the first
    neither = Answer('It says "the sea was calm" [Test 1:1][Test 1:2].', [], 1, [])  # quote is in none
    assert metrics.citation_supported(both, "Test 1:2", paragraphs.get) is True  # the second citation is not blamed
    assert metrics.citation_supported(neither, "Test 1:1", paragraphs.get) is False  # an invented quote still fails
