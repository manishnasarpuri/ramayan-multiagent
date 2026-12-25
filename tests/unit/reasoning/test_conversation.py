"""Tests for the memory of recent questions, with fakes instead of models."""
import pytest  # runs one test over several questions

from ramayana_rag.domain.models import Answer  # result record
from ramayana_rag.reasoning.conversation import KEPT_CONVERSATIONS, ConversationAgent, Rewriter, Turn, points_back  # code under test
from ramayana_rag.reasoning.prompts import REFUSAL_SENTENCE  # standard refusal
from tests.unit.reasoning.fakes import FakeChat, make_hit  # fakes


class FakeAgent:  # stands in for ReasoningAgent
    """Records full searches and answers from old passages."""

    def __init__(self, from_old=True, cited=True):  # whether old passages hold the answer, and whether a search finds one
        self.from_old, self.cited = from_old, cited  # canned behaviour
        self.searched, self.reused = [], []  # questions received by each way

    def reply(self, text, found):  # builds an answer
        """Return a cited answer or a refusal."""
        return Answer(f"{text} [Ayodhya 12:4]", ["Ayodhya 12:4"], 1, []) if found else Answer(REFUSAL_SENTENCE, [], 1, [])  # with or without a source

    def stream(self, question, kanda=None, keep=None, quick=False, thoughtful=False):  # full search
        """Hand over the passages and answer."""
        self.searched.append((question, kanda))  # keep for assertions
        keep([make_hit()])  # passages found
        yield "final", self.reply(f"answer {len(self.searched)}", self.cited)  # numbered, so repeats show

    def covers(self, question, evidence, kanda=None):  # quick check
        """Return the canned verdict."""
        return self.from_old  # whether old passages are enough

    def stream_from(self, question, evidence, thoughtful=False):  # no search
        """Answer from the given passages."""
        self.reused.append((question, list(evidence)))  # keep for assertions
        yield "final", self.reply("from old passages", True)  # canned result


def build(rewritten="Why did Rama leave Ayodhya?", **behaviour):  # wires the memory from fakes
    """Return the conversation agent and the fake it wraps."""
    agent = FakeAgent(**behaviour)  # records calls
    return ConversationAgent(agent, Rewriter(FakeChat([f'{{"question": "{rewritten}"}}'] * 5))), agent  # both


def ask(memory, question, kanda=None, conversation="c1"):  # one question
    """Return the final answer."""
    events = list(memory.stream(question, kanda, conversation))  # drain the stream
    assert [name for name, _ in events].count("final") == 1 and events[-1][0] == "final"  # exactly one, at the end
    return events[-1][1]  # the answer


@pytest.mark.parametrize("question, expected", [  # what each kind of question needs
    ("Why did he do that?", True), ("what happened after that?", True), ("And then?", True), ("Why?", True), ("tell me more", True), ("What did Rama say to him?", True),  # point back
    ("Who was Manthara?", False), ("What does the epic say about the duty owed to friends?", False), ("Which mountain rose out of the sea to offer Hanuman a place to rest?", False)])  # complete
def test_points_back(question, expected):  # rule without a model
    assert points_back(question) is expected  # as listed


def test_repeated_question_is_answered_from_memory():  # no work the second time
    memory, agent = build()  # default behaviour
    first, second = ask(memory, "Who was Manthara?"), ask(memory, "who was manthara", conversation="c2")  # other letters, other conversation
    assert first.text == second.text and len(agent.searched) == 1 and "shown again from memory" in second.trace  # same answer, one search


def test_book_filter_and_refusals_are_not_mixed_up():  # memory must not hide a better answer
    memory, agent = build()  # default behaviour
    ask(memory, "Who was Manthara?"), ask(memory, "Who was Manthara?", kanda="Bala")  # other filter
    assert len(agent.searched) == 2  # searched again
    memory, agent = build(cited=False)  # nothing is found
    ask(memory, "Who was Manthara?"), ask(memory, "Who was Manthara?")  # asked twice
    assert len(agent.searched) == 2  # a refusal is not kept


def test_follow_up_uses_the_passages_already_read():  # no full search
    memory, agent = build(rewritten="What did Rama say about leaving?")  # old passages hold the best sections
    ask(memory, "Why did Rama leave?")  # first question
    answer = ask(memory, "What did he say about it?")  # follow-up
    assert "from old passages" in answer.text and len(agent.searched) == 1  # no second search
    assert agent.reused == [("What did Rama say about leaving?", [make_hit()])]  # full question, same passages
    assert "understood as: What did Rama say about leaving?" in answer.trace  # shown to the reader


def test_follow_up_searches_when_the_passages_do_not_hold_the_answer():  # something new about the same person
    memory, agent = build(rewritten="Who was Rama's teacher?", from_old=False)  # a search would find other sections
    ask(memory, "Why did Rama leave?")  # first question
    ask(memory, "Who was his teacher?")  # follow-up
    assert agent.reused == [] and agent.searched[-1][0] == "Who was Rama's teacher?"  # searched in full words


def test_conversations_are_separate():  # no mixing
    memory, agent = build()  # default behaviour
    ask(memory, "Why did Rama leave?")  # in the first conversation
    ask(memory, "Why did he do that?", conversation="c2")  # nothing to point back to there
    ask(memory, "Why did he go?", conversation=None)  # no conversation at all
    assert agent.reused == [] and len(agent.searched) == 3  # both searched as asked


def test_old_conversations_are_dropped():  # memory stays small
    memory, agent = build()  # default behaviour
    for number in range(KEPT_CONVERSATIONS + 1):  # one too many
        ask(memory, f"Question {number}", conversation=f"c{number}")  # one question each
    ask(memory, "Why did he do that?", conversation="c0")  # the oldest one
    assert agent.reused == []  # it was forgotten


def test_unusable_rewrite_keeps_the_question():  # careless model
    turns = [Turn("Why did Rama leave?", None, "Because.", [])]  # one earlier question
    assert [Rewriter(FakeChat([reply])).rewrite("Why?", turns) for reply in ("no json", '{"question": ""}', "[]")] == ["Why?"] * 3  # as asked


def test_quick_and_full_answers_are_kept_apart():  # switching off must give the fuller answer
    memory, agent = build()  # memory over a fake
    for quick in (True, False, True):  # quick, full, quick again
        list(memory.stream("Who was Manthara?", None, "c1", quick))  # same words
    assert len(agent.searched) == 2  # the third came from memory


def test_every_model_gives_its_own_answer():  # memory must not show the other model's
    agent, now = FakeAgent(), ["gemma"]  # the team, and the model in use
    memory = ConversationAgent(agent, Rewriter(FakeChat([])), lambda: now[0])  # with a switch
    ask = lambda: [payload for name, payload in memory.stream("Why did Rama leave?") if name == "final"][0].trace  # one question
    assert "written by: gemma" in ask() and "shown again from memory" in ask()  # the second time from memory
    now[0] = "gpt"  # switch
    trace = ask()  # the same question
    assert "written by: gpt" in trace and "shown again from memory" not in trace  # written anew
