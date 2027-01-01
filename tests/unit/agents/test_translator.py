"""The translating agent, with a fake team and a fake model."""
from ramayana_rag.agents.translator import TranslatorAgent  # unit under test
from ramayana_rag.domain.models import Answer  # what the team returns
from ramayana_rag.llm.errors import LLMUnavailableError  # the model is gone
from tests.unit.reasoning.fakes import FakeChat  # canned replies

TEXT = "1. Rama leaves for fourteen years [Ayodhya 12:4].\nThe story: He told her [Bala 1:2]. She wept [Bala 1:3]."  # a point and a part
HINDI = "1|राम 14 साल के लिए जाते हैं।\n2|उन्होंने उसे बताया। वह रोई।"  # both lines


class Team:  # same shape as ConversationAgent
    """Returns one answer and remembers what it was asked."""

    def __init__(self, answer: Answer = Answer(TEXT, ["Ayodhya 12:4"], 1, [])) -> None:  # the answer to give
        """Keep the answer."""
        self.answer, self.asked = answer, []  # filled by stream

    def stream(self, question, *rest):  # the usual events
        """Yield progress, a first line and the answer."""
        self.asked.append(question)  # as it arrived
        yield "partial", "1. Rama leaves [Ayodhya 12:4]."  # in English
        yield "final", self.answer  # the end


def run(chat, question, language=None, team=None, freer=None):  # one question
    """Return the events of one question."""
    return list(TranslatorAgent(team or Team(), chat, freer=freer).stream(question, language=language))  # all of them


def test_english_passes_through_without_a_call():  # the usual question costs nothing more
    chat, team = FakeChat([]), Team()  # a call would fail
    assert run(chat, "Why did Rama leave?", team=team)[-1][1] is team.answer and team.asked == ["Why did Rama leave?"]  # unchanged


def test_a_hindi_question_is_searched_in_english_and_answered_in_hindi():  # the main use
    chat, team = FakeChat(["\"Why did Rama leave?\"", HINDI]), Team()  # question, then answer
    events = run(chat, "राम क्यों गए?", team=team)  # in Hindi
    final = events[-1][1]  # the end
    assert team.asked == ["Why did Rama leave?"] and final.language == "hi" and final.english == TEXT  # the team knows only English
    assert final.text == "1. राम 14 साल के लिए जाते हैं। [Ayodhya 12:4]\nThe story: उन्होंने उसे बताया। वह रोई। [Bala 1:2] [Bala 1:3]"  # numbers, heading and sources are kept
    assert final.citations == ["Ayodhya 12:4"] and final.missing is None and final.trace[0] == "question in English: Why did Rama leave?"  # the reader can check it
    assert events[-3][1].startswith("1. राम") and "He told her" in events[-3][1]  # line by line, the rest still in English
    assert "[Bala" not in chat.calls[1]["messages"][1]["content"] and "14 years" in chat.calls[1]["messages"][1]["content"] and "Rama = राम" in chat.calls[1]["messages"][0]["content"]  # what the model gets


def test_a_line_with_a_fault_is_tried_again_with_the_reason():  # Ravana instead of Rama
    first, second = FakeChat(["1|रावण 14 साल के लिए जाते हैं।\n2|उन्होंने उसे बताया। वह रोई।"]), FakeChat(["1|राम 14 साल के लिए जाते हैं।"])  # wrong, then right
    final = run(first, "Why did Rama leave?", "hi", freer=second)[-1][1]  # an English question
    asked = second.calls[0]["messages"]  # the second try
    assert "राम 14" in final.text and final.missing is None and "Ravana" in asked[0]["content"] and asked[1]["content"].startswith("1|") and "2|" not in asked[1]["content"]  # only the wrong line


def test_a_line_that_stays_wrong_stays_in_english():  # better than a false statement
    wrong = "1|रावण जाते हैं।"  # twice
    final = run(FakeChat([wrong + "\n2|उन्होंने उसे बताया। वह रोई।", wrong]), "Why did Rama leave?", "hi")[-1][1]  # no better model
    assert final.text.startswith("1. Rama leaves for 14 years") is False and final.text.startswith("1. Rama leaves for fourteen years") and "1 line could not" in final.missing  # said openly


def test_a_failing_model_does_not_lose_the_answer():  # it is finished and checked
    class Gone(FakeChat):  # switched off in the meantime
        """Fails at every call."""

        def stream(self, role, messages):  # as the real client does
            """Raise the usual error."""
            raise LLMUnavailableError("gone")  # no reply
            yield  # makes it a generator
    final = run(Gone([]), "Who is Rama?", "te")[-1][1]  # an English question
    assert "Rama leaves" in final.text and "2 lines could not" in final.missing and final.citations  # in English


def test_the_same_answer_is_translated_only_once():  # asked again
    agent = TranslatorAgent(Team(), FakeChat([HINDI]))  # one reply only
    assert [list(agent.stream("Why?", language="hi"))[-1][1].text for _ in range(2)][0].startswith("1. राम")  # a third call would fail


def test_refusals_and_remarks_are_translated_too():  # no English left over
    team = Team(Answer("The text does not cover this question.", [], 1, [], "The end is missing."))  # with a remark
    final = run(FakeChat(["1|पुस्तक में इसका उत्तर नहीं है।\n2|अंत नहीं है।"]), "Who is Rama?", "hi", team)[-1][1]  # both
    assert final.text == "पुस्तक में इसका उत्तर नहीं है।" and final.missing == "अंत नहीं है।" and not final.citations  # still a refusal


def test_an_unusable_question_is_searched_as_it_is():  # the model did not translate
    team = Team()  # watch what arrives
    run(FakeChat(["राम", HINDI]), "राम क्यों गए?", team=team)  # still Hindi
    assert team.asked == ["राम क्यों गए?"]  # better than nothing
