"""Tests for the answerer."""
import pytest  # expects a failure

from ramayana_rag.llm.errors import LLMUnavailableError, ReplyCut  # what may go wrong
from ramayana_rag.reasoning.answerer import START_AGAIN, Answerer  # code under test
from tests.unit.reasoning.fakes import FakeChat, make_hit  # fakes


def test_answerer_sends_numbered_evidence():  # numbers are quicker to write than full references
    chat = FakeChat(["1. He left [1].", "Rama left [1]."])  # canned points and answer
    text = Answerer(chat, written=True).write("Where did Rama go?", [make_hit()])  # both steps
    assert text == "Rama left [Ayodhya 12:4]."  # the number became the place in the book
    prompt = " ".join(m["content"] for m in chat.calls[0]["messages"])  # all prompt text
    assert "[1]\nRama went to the forest." in prompt  # number and text present
    assert chat.calls[0]["role"] == "generator"  # generator role


def test_answer_prompt_has_refusal_sentence_matching_eval_phrase():  # the refusal wording must satisfy the evaluation check
    from eval.metrics import REFUSAL  # the phrase check used by the evaluation
    from ramayana_rag.reasoning.prompts import ANSWER_SYSTEM, REFUSAL_SENTENCE  # prompt text and the exact sentence
    assert REFUSAL.search(REFUSAL_SENTENCE)  # the sentence is recognised as a refusal
    assert REFUSAL_SENTENCE in ANSWER_SYSTEM  # the prompt tells the model to use it


def test_question_comes_after_the_passages():  # the question sits next to where the answer starts
    chat = FakeChat(["points", "ok"])  # canned replies
    Answerer(chat, written=True).write("Where did Rama go?", [make_hit()])  # both steps
    user = chat.calls[0]["messages"][1]["content"]  # the user message
    assert user.index("Rama went to the forest.") < user.index("Where did Rama go?")  # passages first


def test_answer_prompt_asks_to_explain_first_then_quote():  # explanation precedes the supporting quote
    from ramayana_rag.reasoning.prompts import ANSWER_SYSTEM, REFUSAL_SENTENCE  # prompt text and the refusal wording
    assert "own words" in ANSWER_SYSTEM and "two to six sentences" in ANSWER_SYSTEM  # explain-first instruction
    assert "every part of the question" in ANSWER_SYSTEM and "support" in ANSWER_SYSTEM  # coverage and quote role
    assert REFUSAL_SENTENCE in ANSWER_SYSTEM  # refusal rule kept


def test_answer_is_written_from_the_key_points():  # nothing important is left out
    chat = FakeChat(["1. He kept his father's word [Ayodhya 12:4].", "answer"])  # points, then the answer
    Answerer(chat, written=True).write("Why did Rama leave?", [make_hit()])  # both steps
    first, second = (call["messages"][1]["content"] for call in chat.calls)  # the two user messages
    assert "He kept his father's word" in second and "He kept his father's word" not in first  # the list reaches the second step
    shared = first.index("Task:")  # where the two prompts may start to differ
    assert first[:shared] == second[:shared] and chat.calls[0]["messages"][0] == chat.calls[1]["messages"][0]  # same start, so it is read once


def test_no_points_means_refusal_without_a_second_call():  # quick answer for uncovered questions
    chat = FakeChat(["The text does not cover this question."])  # only one reply is available
    assert Answerer(chat).write("Who invented the telephone?", [make_hit()]) == "The text does not cover this question."  # declined
    assert len(chat.calls) == 1  # nothing more was asked


def test_key_points_are_the_answer_by_default():  # one call is enough
    chat = FakeChat(["1. Rama left [1]."])  # only one reply is available
    assert Answerer(chat).write("Why did Rama leave?", [make_hit()]) == "1. Rama left [Ayodhya 12:4]."  # shown as they are


def test_points_arrive_line_by_line():  # each one as soon as it is complete
    chat = FakeChat(["1. Rama left [1].\n\n2. Sita followed [2]."])  # two points with a blank line between
    lines = Answerer(chat).lines("Who left?", [make_hit(), make_hit(start=5, end=5)])  # nothing has run yet
    assert list(lines) == ["1. Rama left [Ayodhya 12:4].", "2. Sita followed [Ayodhya 12:5]."]  # whole lines with their places


def test_model_is_stopped_after_the_most_points_allowed():  # the model does not keep to the limit by itself
    from ramayana_rag.reasoning.prompts import MOST_POINTS  # the limit
    reply = "Points:\n" + "\n".join(f"{n}. Fact {n} [1]." for n in range(1, MOST_POINTS + 5))  # a heading and four points too many
    lines = list(Answerer(FakeChat([reply])).lines("Who left?", [make_hit()]))  # all lines shown
    assert len(lines) == MOST_POINTS and lines[0].startswith("1. ") and lines[-1].startswith(f"{MOST_POINTS}. ")  # the allowed points, without the heading
    told = list(Answerer(FakeChat([reply + "\nThe story: He left [1]."])).lines("Who left?", [make_hit()], True))  # a thoughtful answer goes on
    assert len(told) == MOST_POINTS + 1 and told[-1].startswith("The story")  # the points too many are left out, the story is not


def test_answers_stay_short():  # eight points and a long story were too much to read
    from ramayana_rag.reasoning.prompts import MOST_POINTS, points_messages  # the limit and the instruction
    assert MOST_POINTS == 4  # at most
    for thoughtful in (False, True):  # both kinds of answer
        assert "at most 4 short points" in points_messages("Who left?", [make_hit()], thoughtful)[1]["content"]  # the model is told the same number
    assert "The story: three sentences" in points_messages("Who left?", [make_hit()], True)[1]["content"]  # and a short story


def test_words_before_the_first_point_are_shown_only_without_points():  # they say nothing about the book
    assert list(Answerer(FakeChat(["To answer \"Who left?\", these points are needed:\n1. Rama left [1]."])).lines("Who left?", [make_hit()])) == ["1. Rama left [Ayodhya 12:4]."]  # gone
    assert list(Answerer(FakeChat(["I am not sure.\nPerhaps."])).lines("Who left?", [make_hit()])) == ["I am not sure.", "Perhaps."]  # nothing else came


def test_a_heading_on_its_own_line_joins_its_text():  # Gemma does this sometimes
    reply = "1. He left [1].\nThe story:\nHe wept [1].\n\n**A question for you:**\nWould you go?"  # two headings
    assert list(Answerer(FakeChat([reply])).lines("Why?", [make_hit()], True)) == ["1. He left [Ayodhya 12:4].", "The story: He wept [Ayodhya 12:4].", "A question for you: Would you go?"]  # one line each


def test_the_model_is_stopped_after_a_refusal():  # it would tell something else
    from ramayana_rag.reasoning.prompts import REFUSAL_SENTENCE  # exact wording
    assert list(Answerer(FakeChat([f"Short answer: {REFUSAL_SENTENCE}\nThe story: He left [1]."])).lines("Who?", [make_hit()], True)) == [REFUSAL_SENTENCE]  # only this


def test_a_model_that_repeats_itself_is_asked_again():  # seen with "who is tamra"
    stuck = FakeChat(["1. A daughter [1].\n2. A mother [1].\n3. A mother [2].\n4. A mother [1].\n"])  # the same words, other sources
    steadier = FakeChat(["1. The mother of five [1]."])  # second try
    assert list(Answerer(stuck, steadier=steadier).lines("Who is Tamra?", [make_hit()])) == ["1. A daughter [Ayodhya 12:4].", "2. A mother [Ayodhya 12:4].", START_AGAIN, "1. The mother of five [Ayodhya 12:4]."]  # stopped at the first repeat
    assert steadier.calls[0]["messages"] == stuck.calls[0]["messages"]  # the same prompt, so it is read once
    again = FakeChat(["1. A daughter [1].\n2. A mother [1].\n3. A mother [2].\n"]), FakeChat(["1. The mother of five [1]."])  # fresh replies
    assert Answerer(again[0], steadier=again[1]).write("Who is Tamra?", [make_hit()]) == "1. The mother of five [Ayodhya 12:4]."  # only the second try counts


def test_nothing_but_a_cut_reply_is_a_failure():  # and not "the text does not cover this question"
    class Cut:  # a model that never gets to the point
        """Uses up its length before the first line is finished."""
        def stream(self, role, messages):  # as the real one
            """Yield half a line."""
            yield "Let me see"  # no point
            raise ReplyCut  # no room left
    with pytest.raises(LLMUnavailableError) as failure:  # the page shows the advice
        list(Answerer(Cut()).lines("Who left?", [make_hit()]))  # read all
    assert "without an answer" in failure.value.advice  # plain words


def test_divider_lines_are_no_repetition():  # some models separate the parts with them
    parts = FakeChat(["1. He left [1].\n---\nThe story: He wept [1].\n---\n***\nA question for you: Would you go?\n---"])  # four lines without a word
    assert list(Answerer(parts, steadier=FakeChat([])).lines("Why?", [make_hit()], True)) == ["1. He left [Ayodhya 12:4].", "The story: He wept [Ayodhya 12:4].", "A question for you: Would you go?"]  # left out, and no second call
