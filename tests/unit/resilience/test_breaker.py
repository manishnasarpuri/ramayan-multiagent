"""The circuit breaker and a model behind it."""
import pytest  # raises check

from ramayana_rag.llm.errors import LLMUnavailableError, ReplyCut, Stopped  # what may happen
from ramayana_rag.llm.guarded import GuardedModel  # unit under test
from ramayana_rag.resilience.breaker import CLOSED, OPEN, TRYING, CircuitBreaker  # unit under test


class Model:  # a service that does what it is told
    """Replies, or raises what stands in its list."""

    def __init__(self, *plan) -> None:  # texts and errors
        """Keep the plan."""
        self.plan, self.calls = list(plan), 0  # one entry for each call

    def chat(self, role, messages, json_mode):  # one call
        """Do the next thing."""
        self.calls += 1  # it was really asked
        step = self.plan.pop(0)  # what to do
        if isinstance(step, BaseException):  # fail
            raise step  # as planned
        return step  # or reply

    def stream(self, role, messages):  # the same in pieces
        """Yield the letters of the next reply; an error comes after the first letter when it holds one."""
        yield from self.chat(role, messages, False)  # letters


def breaker():  # with an invented clock
    """Return a breaker that opens after three failures for thirty seconds, and its clock."""
    now = [100.0]  # any time
    return CircuitBreaker("test", 3, 30, lambda: now[0]), now  # both


def test_it_opens_after_three_failures_and_closes_after_a_good_trial():  # the whole way
    guard, now = breaker()  # closed
    for _ in range(2):  # not enough
        guard.bad()  # a failure
    guard.good()  # in between it answered
    for _ in range(3):  # in a row
        assert guard.wait() == 0  # still asked
        guard.bad()  # a failure
    assert guard.state == OPEN and guard.wait() == 30  # left alone
    now[0] += 30  # the pause is over
    assert guard.wait() == 0 and guard.state == TRYING and guard.wait() > 0  # one request goes through, a second one does not
    guard.bad()  # still down
    assert guard.state == OPEN and guard.wait() == 30  # another pause, after a single failure
    now[0] += 30  # over again
    assert guard.wait() == 0  # the next trial
    guard.good()  # it answers
    assert guard.state == CLOSED and guard.wait() == 0 == guard.wait()  # normal again


def test_a_trial_that_is_given_up_does_not_close_the_way():  # the reader clicked Stop
    guard, now = breaker()  # closed
    for _ in range(3):  # enough
        guard.bad()  # a failure
    now[0] += 30  # the pause is over
    assert guard.wait() == 0  # the trial
    guard.undecided()  # given up
    assert guard.wait() == 0  # the next one tries
    now[0] += 31  # it never comes back, not even as given up
    assert guard.wait() == 0  # another one may try


def test_a_model_that_is_down_is_not_asked_again_and_again():  # the main use
    guard, now = breaker()  # closed
    model = Model(*[LLMUnavailableError("down", "Start Ollama.")] * 3, "hello")  # down, then well
    guarded = GuardedModel(model, guard)  # behind the breaker
    for _ in range(3):  # three readers
        with pytest.raises(LLMUnavailableError):  # each gets the usual error
            guarded.chat("generator", [], False)  # really asked
    with pytest.raises(LLMUnavailableError) as told:  # the fourth
        list(guarded.stream("generator", []))  # at once
    assert model.calls == 3 and "Start Ollama." in told.value.advice and "30 seconds" in told.value.advice  # not asked, and told what to do and when
    now[0] += 30  # the pause is over
    assert "".join(guarded.stream("generator", [])) == "hello" and guard.state == CLOSED  # well again


def test_only_failures_of_the_service_count():  # not what the reader or the app does
    guard, _ = breaker()  # closed
    guarded = GuardedModel(Model(*[Stopped()] * 4, *[ValueError("too long")] * 4), guard)  # eight that do not count
    for error in [Stopped] * 4 + [ValueError] * 4:  # in this order
        with pytest.raises(error):  # passed on
            guarded.chat("generator", [], False)  # one call
    class Long(Model):  # reaches the greatest length
        """Breaks off after two letters."""

        def stream(self, role, messages):  # in pieces
            """Yield a little and stop."""
            yield "ab"  # something
            raise ReplyCut  # the end is missing
    with pytest.raises(ReplyCut):  # passed on
        list(GuardedModel(Long(), guard).stream("generator", []))  # one call
    assert guard.state == CLOSED and guard._failed == 0  # nothing counted


def test_a_reader_who_leaves_early_closes_the_reply():  # the model must stop writing
    guard, _ = breaker()  # closed
    pieces = GuardedModel(Model("hello"), guard).stream("generator", [])  # not begun
    next(pieces)  # the first letter
    pieces.close()  # leaves
    assert guard.state == CLOSED and guard._failed == 0  # no failure
