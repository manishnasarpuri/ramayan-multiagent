"""Errors raised by the model clients.

Used for every model call: raised when the model cannot be reached, fails, or stops too early.
"""

START_OLLAMA = "The model server is not reachable. Start Ollama and ask again."  # the usual advice


class LLMUnavailableError(Exception):  # one error type for any model that does not answer
    """Raised when the model cannot be used; the advice is shown to the reader, the rest only to developers."""

    def __init__(self, detail: str, advice: str = START_OLLAMA) -> None:  # what happened, and what to do
        """Keep the advice beside the technical detail."""
        super().__init__(detail)  # as usual
        self.advice = advice  # in plain words


class ModelFailedError(LLMUnavailableError):  # the server is there, but it did not do its work
    """Raised when the model refuses a request or breaks off in the middle."""


class ReplyCut(Exception):  # no failure of the connection
    """Raised at the end of a reply that was stopped before it was finished, after everything that arrived was handed over."""


class Stopped(Exception):  # wanted by the reader
    """Raised inside a call of the model when the reader has clicked Stop or closed the page."""
