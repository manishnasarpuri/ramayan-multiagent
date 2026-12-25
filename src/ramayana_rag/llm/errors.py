"""Errors raised by the model clients.

Any stage that calls the model: raised when it cannot be reached.
"""

START_OLLAMA = "The model server is not reachable. Start Ollama and ask again."  # the usual advice


class LLMUnavailableError(Exception):  # one error type for any model that does not answer
    """Raised when the model cannot be used; the advice is shown to the reader, the rest only to developers."""

    def __init__(self, detail: str, advice: str = START_OLLAMA) -> None:  # what happened, and what to do
        """Keep the advice beside the technical detail."""
        super().__init__(detail)  # as usual
        self.advice = advice  # in plain words
