"""A model behind a circuit breaker: when it fails again and again, the reader gets an answer at once instead of waiting for the next failure.

Used for every call of a language model while questions are answered.
"""
import math  # whole seconds for the reader
from typing import Iterator  # return type

from ramayana_rag.domain.protocols import ChatModel  # what every model is
from ramayana_rag.llm.errors import LLMUnavailableError, ReplyCut  # failures, and a long reply
from ramayana_rag.resilience.breaker import CircuitBreaker  # decides


class GuardedModel:  # implements the ChatModel protocol
    """Passes calls on while the service is well, and refuses them at once while it is not."""

    def __init__(self, model: ChatModel, breaker: CircuitBreaker) -> None:  # injected
        """Keep the model and the breaker of its service; several models may share one."""
        self._model, self._breaker = model, breaker  # both

    def _enter(self) -> None:  # before every call
        """Raise the usual error when the service is left alone at the moment."""
        left = self._breaker.wait()  # zero means go
        if left:  # not now
            raise LLMUnavailableError(f"circuit breaker {self._breaker.name} is open", f"{self._breaker.reason} It failed several times, so the app leaves it alone for a moment. Please try again in {math.ceil(left)} seconds.".strip())  # when

    def _failed(self, error: LLMUnavailableError) -> None:  # after a failure
        """Count it, together with the advice for the reader."""
        self._breaker.bad(error.advice)  # repeated while the breaker is open

    def chat(self, role: str, messages: list[dict], json_mode: bool) -> str:  # one model call
        """Return the reply of the model."""
        self._enter()  # or refuse
        try:  # the service may be down
            reply = self._model.chat(role, messages, json_mode)  # the call itself
        except LLMUnavailableError as error:  # it is
            self._failed(error)  # one more failure
            raise  # as usual
        except BaseException:  # stopped by the reader, or a mistake of the app
            self._breaker.undecided()  # not the fault of the service
            raise  # as usual
        self._breaker.good()  # it answers
        return reply  # its text

    def stream(self, role: str, messages: list[dict]) -> Iterator[str]:  # one model call, piece by piece
        """Yield the reply of the model while it is being written."""
        self._enter()  # or refuse
        decided = False  # nothing has arrived
        pieces = self._model.stream(role, messages)  # nothing is sent yet
        try:  # the service may be down, or the reader may leave
            for piece in pieces:  # as they arrive
                if not decided:  # the first one
                    self._breaker.good()  # it answers
                    decided = True  # known
                yield piece  # pass it on
            self._breaker.good()  # also when the reply was empty
            decided = True  # known
        except LLMUnavailableError as error:  # down, or broken off
            self._failed(error)  # one more failure
            decided = True  # known
            raise  # as usual
        except ReplyCut:  # a long reply is a sign of health
            self._breaker.good()  # it answers
            decided = True  # known
            raise  # as usual
        finally:  # in every case
            getattr(pieces, "close", lambda: None)()  # hang up
            if not decided:  # the reader left early
                self._breaker.undecided()  # the next request is the trial
