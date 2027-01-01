"""The switch between the local model, OpenAI and Cloudflare. It moves only after the connection was tested.

The reader chooses who writes, and every call of a language model goes to the chosen one.
"""
import logging  # details of an unexpected failure
from typing import Callable, Iterator  # types of the tests and the pieces

from ramayana_rag import question_log  # says in the report who writes
from ramayana_rag.domain.protocols import ChatModel  # what both models are
from ramayana_rag.llm.errors import LLMUnavailableError  # a test that failed
from ramayana_rag.llm.model_lock import MODEL_LOCK  # held while a question is answered

LOCAL, OPENAI, CLOUDFLARE = "local", "openai", "cloudflare"  # the positions of the switch
BUSY = "A question is being answered. Switch when it is finished."  # reason for waiting
LOGGER = logging.getLogger(__name__)  # server log


class ModelChoice:  # one job: knowing which model is in use
    """Remembers the chosen model until the engine stops; every start begins with the local one, so nothing leaves the computer by accident."""

    def __init__(self, names: dict[str, str], tests: dict[str, Callable[[], None]], first: str = LOCAL) -> None:  # name and connection test of each model
        """Begin with the local model, or on a host with the only one there is."""
        self._names, self._tests = names, tests  # by position of the switch
        self.current = first  # at home never one on the internet without being asked

    @property  # read like a value
    def name(self) -> str:  # for the page and the report
        """Return the name of the model in use."""
        return self._names[self.current]  # such as gpt-6-luna

    def choose(self, wanted: str) -> tuple[bool, str]:  # the reader moved the switch
        """Test the connection to a model and switch only when it works; return whether it did, and a sentence for the reader."""
        if not MODEL_LOCK.acquire(blocking=False):  # an answer must come from one model
            return False, BUSY  # not now
        try:  # the lock must be given back
            self._tests[wanted]()  # raises when something is wrong
            self.current = wanted  # only now
            question_log.note(f"Connection tested. From now on {self.name} writes the answers.")  # in the report
            return True, f"Connection tested. {self.name} writes the answers now."  # for the page
        except LLMUnavailableError as error:  # not usable
            question_log.note(f"No switch to {self._names[wanted]}: {error}")  # in the report
            return False, error.advice  # what to do
        except Exception:  # a fault in the program
            LOGGER.exception("connection test failed")  # details stay in the server log
            return False, "The connection test failed for an unknown reason. The model was not changed."  # short message
        finally:  # in any case
            MODEL_LOCK.release()  # questions may go on


class ChosenModel:  # implements the ChatModel protocol
    """Passes every call to the model that is in use at that moment."""

    def __init__(self, choice: ModelChoice, models: dict[str, ChatModel]) -> None:  # the switch and all models
        """Keep the models; making them sends nothing."""
        self._choice, self._models = choice, models  # looked up at every call

    def chat(self, role: str, messages: list[dict], json_mode: bool) -> str:  # one model call
        """Return the reply of the chosen model."""
        return self._models[self._choice.current].chat(role, messages, json_mode)  # pass it on

    def stream(self, role: str, messages: list[dict]) -> Iterator[str]:  # one model call, piece by piece
        """Yield the reply of the chosen model; closing this closes the request behind it too."""
        yield from self._models[self._choice.current].stream(role, messages)  # pass it on
