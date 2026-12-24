"""The report on every question: what it says, where it goes, and that it is silent unless it is opened."""
import pytest  # fixtures

from ramayana_rag import question_log  # unit under test
from ramayana_rag.domain.models import Answer  # result record
from ramayana_rag.reasoning.conversation import ConversationAgent  # begins and ends a report
from tests.unit.agents.test_orchestrator import team  # all agents over a small book


@pytest.fixture  # a log in a temporary folder
def report(tmp_path):  # closes it afterwards
    """Open the log and return a function that reads it."""
    path = tmp_path / "logs" / "questions.log"  # the folder does not exist yet
    question_log.open_log(path)  # start writing
    yield lambda: path.read_text(encoding="utf-8")  # what is in it so far
    question_log.open_log(None)  # silent again for other tests


class FakeAgent:  # stands in for the team of agents
    """Gives one point and an answer with a source."""

    def stream(self, question, kanda=None, keep=None, quick=False, thoughtful=False):  # same shape as the real method
        """Yield a point and the end."""
        yield "partial", "1. He left [Bala 1:1]."  # growing answer
        yield "final", Answer("1. He left [Bala 1:1].\n2. She wept [Bala 1:2].", ["Bala 1:1", "Bala 1:2"], 1, [], None, [])  # result

    def covers(self, question, evidence, kanda=None):  # never enough
        """Ask for a new search."""
        return False  # always


def test_a_question_and_its_repeat_are_explained(report):  # the usual course
    agent = ConversationAgent(FakeAgent(), None)  # no follow-up, so no rewriter
    list(agent.stream("Why did  Rama leave?", None, "c")), list(agent.stream("why did rama leave", "Bala", "c", True)), list(agent.stream("Why did Rama leave?", None, "c"))  # new, other settings, and again
    text = report()  # three reports
    assert "QUESTION  Why did Rama leave?" in text and "all books, full answer" in text and "only Bala, Quick answer" in text  # what was asked, and how
    assert text.count("a new question, so everything is searched") == 2 and "asked before, so the saved answer is shown" in text  # which way was taken
    assert text.count("DONE: 2 lines with 2 different sources.") == 3  # every report has an end


def test_a_stopped_question_says_so(report):  # the Stop button
    events = ConversationAgent(FakeAgent(), None).stream("Why?", None, "c")  # one question
    next(events), events.close()  # the reader leaves after the first point
    assert "PROBLEM: Stopped, or the page was closed" in report() and "DONE" not in report()  # not reported as finished


def test_every_agent_explains_its_part(report, tmp_path):  # the most useful part
    list(ConversationAgent(team(tmp_path, "1. Varuna sends a storm [2].")[0], None).stream("Who sends the storm?"))  # as the app does
    text = report()  # its report
    for part in ("RESEARCH: PLAN: one search", "- Bala 2 (The storm)", "RESEARCH: READING LIST:", "Bala 2 (The storm): 3 of 3 paragraphs", "COVERAGE:", "WRITER: READ:", "WRITER: WRITE: 1 line written", "CHECKER: every source exists", "DONE: 1 lines"):  # in this order
        assert part in text  # said
        text = text[text.index(part):]  # the next one comes later


def test_it_is_silent_until_it_is_opened(tmp_path, capsys):  # tests and other commands
    question_log.begin("q", None, False), question_log.step("Search", "x"), question_log.end("y")  # nobody listens
    assert capsys.readouterr() == ("", "") and not list(tmp_path.iterdir())  # no text and no file


def test_opening_twice_does_not_double_the_lines(report, tmp_path):  # a second start
    question_log.open_log(tmp_path / "second.log"), question_log.problem("only once")  # another file
    assert (tmp_path / "second.log").read_text(encoding="utf-8").count("only once") == 1 and "only once" not in report()  # one line, in the new file only
