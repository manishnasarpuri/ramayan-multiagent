"""Stop reaches the model at once, also while it is still reading and has sent nothing."""
import socket  # a pretended model server
import threading  # the reader and the model work at the same time
import time  # how long a stop takes

import httpx  # an answered request
import pytest  # many cases

from ramayana_rag.llm.errors import Stopped  # what a stopped call raises
from ramayana_rag.llm.ollama_client import OllamaChatModel, httpx_post, httpx_stream  # the real transports
from ramayana_rag.llm.openai_client import OpenAIChatModel  # the other model
from ramayana_rag.llm.stopping import StopSignal, listening_to, stoppable  # units under test

ASK = [{"role": "user", "content": "Why?"}]  # any question


@pytest.fixture  # a model that never says anything
def silent():  # accepts a request and waits
    """Return the address of a server that only listens, and the moments at which its callers left."""
    door, left = socket.create_server(("127.0.0.1", 0)), []  # any free port, for the length of a test
    def serve():  # one caller after the other
        """Read until the caller hangs up."""
        while True:  # until the door is closed
            try:  # the test may be over
                caller, _ = door.accept()  # somebody calls
                while caller.recv(4096):  # the question
                    pass  # no answer
                left.append(time.monotonic())  # hung up
            except OSError:  # the door is closed
                return  # done
    threading.Thread(target=serve, daemon=True).start()  # beside the test
    yield f"http://127.0.0.1:{door.getsockname()[1]}", left  # to be called
    door.close()  # no more callers


@pytest.mark.parametrize("ask", [lambda model: list(model.stream("generator", ASK)), lambda model: model.chat("generator", ASK, True)])  # an answer, and a picture or a follow-up
def test_a_stop_hangs_up_at_once(silent, ask):  # instead of waiting for the first word
    address, left = silent  # a server that would never answer
    signal, ended = StopSignal(), []  # as for one question
    def work():  # as the engine does it
        """Ask the model and note how it ended."""
        with listening_to(signal), pytest.raises(Stopped):  # not a failure of the model
            ask(OllamaChatModel(httpx_post, "m", "m", address, http_stream=httpx_stream))  # the real client
        ended.append(time.monotonic())  # over
    worker = threading.Thread(target=work)  # one thread for each question
    worker.start(), time.sleep(0.3)  # the model is "reading" now
    begun = time.monotonic()  # the reader clicks
    signal.stop()  # from another thread
    worker.join(3)  # it has to end by itself
    time.sleep(0.1)  # the server notices too
    assert ended and ended[0] - begun < 1 and left and left[0] - begun < 1  # both sides are free


def test_nothing_is_asked_after_a_stop():  # the reader left during the search
    signal = StopSignal()  # for one question
    signal.stop()  # before the model was asked
    with listening_to(signal), pytest.raises(Stopped):  # at the door
        list(OpenAIChatModel("m", lambda: "k", transport=httpx.MockTransport(lambda request: pytest.fail("it was asked"))).stream("generator", ASK))  # costs nothing


def test_without_a_reader_nothing_changes():  # such as the notes command
    with stoppable() as extra:  # nobody can stop it
        assert extra == {}  # an ordinary request
