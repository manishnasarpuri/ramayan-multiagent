"""Tests for the switch between the local model and OpenAI."""
import threading  # a question on another thread

from ramayana_rag.llm.errors import LLMUnavailableError  # a failed test
from ramayana_rag.llm.model_choice import LOCAL, OPENAI, ChosenModel, ModelChoice  # classes under test
from ramayana_rag.llm.model_lock import MODEL_LOCK  # held while a question is answered
from tests.unit.reasoning.fakes import FakeChat  # a pretended model


def refuse():  # a connection that does not work
    raise LLMUnavailableError("401", "OpenAI refused the key.")  # with advice


def make(openai=lambda: None):  # builds a switch
    """Return a switch whose local test always works."""
    return ModelChoice({LOCAL: "gemma", OPENAI: "gpt"}, {LOCAL: lambda: None, OPENAI: openai})  # names and tests


def test_the_switch_changes_only_after_a_good_test():  # the point of it all
    good, bad = make(), make(refuse)  # two switches
    assert good.current == LOCAL and good.choose(OPENAI)[0] and good.current == OPENAI and good.name == "gpt"  # changed
    assert bad.choose(OPENAI) == (False, "OpenAI refused the key.") and bad.current == LOCAL  # stays, with the reason
    assert good.choose(LOCAL)[0] and good.current == LOCAL  # and back


def test_an_unexpected_failure_does_not_switch():  # anything may happen
    def broken():  # a fault in the program
        raise ValueError("secret")  # no advice
    choice = make(broken)  # a switch
    done, words = choice.choose(OPENAI)  # try
    assert not done and "secret" not in words and choice.current == LOCAL  # stays


def test_no_switch_while_a_question_is_answered():  # half an answer from each would be wrong
    choice, held, free = make(), threading.Event(), threading.Event()  # and two signs
    def asking():  # a question
        with MODEL_LOCK:  # as the engine does
            held.set()  # it has begun
            free.wait(5)  # it takes a while
    thread = threading.Thread(target=asking)  # beside this one
    thread.start()  # begin
    held.wait(5)  # until it has begun
    done, words = choice.choose(OPENAI)  # try
    free.set()  # let it finish
    thread.join()  # wait for it
    assert not done and "question" in words and choice.current == LOCAL  # refused
    assert choice.choose(OPENAI)[0]  # now it works


def test_calls_go_to_the_chosen_model():  # one writer at a time
    here, there, choice = FakeChat(["a", "b"]), FakeChat(["c", "d"]), make()  # two models
    chat = ChosenModel(choice, {LOCAL: here, OPENAI: there})  # looks like one
    assert chat.chat("generator", [], False) == "a" and not there.calls  # local at first; OpenAI hears nothing
    choice.choose(OPENAI)  # change
    assert chat.chat("generator", [], False) == "c" and "".join(chat.stream("generator", [])) == "d" and len(here.calls) == 1  # from now on
