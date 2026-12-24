"""Errors raised by the model client.

Any stage that calls the model: raised when it cannot be reached.
"""


class LLMUnavailableError(Exception):  # one error type for any unreachable model server
    """Raised when the local model server cannot be reached."""
