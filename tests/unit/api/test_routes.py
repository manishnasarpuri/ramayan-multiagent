"""Tests for the HTTP endpoints, using a fake agent so no model runs."""
import threading  # builds the overlap detector
import time  # lets the fake agent hold its turn briefly
from concurrent.futures import ThreadPoolExecutor  # sends two requests at once

import pytest  # many cases
from fastapi.testclient import TestClient  # in-process HTTP client

from ramayana_rag.api.app import create_app  # factory under test
from ramayana_rag.domain.models import Answer  # result record the fake agent returns
from ramayana_rag.voice.listener import CannotListen  # reason for a refusal

HERE = "http://127.0.0.1:8001"  # the engine answers only under the names of this computer


class FakeAgent:  # same stream shape as ConversationAgent
    """Yields one status and one final event; records overlapping calls."""

    def __init__(self, pause: float = 0.0) -> None:  # pause simulates model time
        self.pause = pause  # seconds to hold inside a call
        self.active = 0  # calls currently inside stream
        self.max_active = 0  # highest overlap seen
        self.guard = threading.Lock()  # protects the counters

    def stream(self, question, kanda=None, conversation=None, quick=False, picture=None, thoughtful=False, language=None):  # mirrors TranslatorAgent.stream
        """Yield a status event and then the final answer."""
        with self.guard:  # update the counters safely
            self.active += 1  # one more call inside
            self.max_active = max(self.max_active, self.active)  # remember the peak
        try:  # make sure the counter is lowered afterwards
            yield "status", "working"  # progress event
            time.sleep(self.pause)  # pretend to think
            yield "final", Answer("Rama went to the forest [Ayodhya 12:4]", ["Ayodhya 12:4"], 1, [], None, [])  # result
        finally:  # runs on completion or disconnect
            with self.guard:  # update the counters safely
                self.active -= 1  # this call has left


def make_client(agent=None, status=None, lookup=None):  # builds an app with fakes
    """Return a test client over an app wired with the given fakes."""
    agent = agent or FakeAgent()  # default fake agent
    status = status or (lambda: {"index_ready": True, "ollama_ok": True})  # default status source
    lookup = lookup or (lambda pid: "Rama left Ayodhya." if pid == "Ayodhya 12:4" else None)  # default passage source
    return TestClient(create_app(agent, status, lookup), base_url=HERE)  # wire and wrap


def test_status_shape():  # the status route returns both flags
    """The status body has index_ready and ollama_ok."""
    body = make_client().get("/api/status").json()  # call the route
    assert body == {"index_ready": True, "ollama_ok": True, "busy": False, "in_line": 0, "chapters_noted": 0, "chapters": 0, "quick_ready": False, "model": "local", "model_name": "", "hosted": False}  # exact shape


def test_status_reports_ollama_down():  # review focus 4
    """A down model server gives a readable status, not an error."""
    client = make_client(status=lambda: {"index_ready": False, "ollama_ok": False})  # both down
    response = client.get("/api/status")  # call the route
    assert response.status_code == 200  # still a normal reply
    assert response.json()["ollama_ok"] is False  # the flag says down


def test_ask_rejects_blank_question():  # review focus 2
    """A whitespace-only question is refused with 422 and the agent is never called."""
    agent = FakeAgent()  # watch for calls
    response = make_client(agent).post("/api/ask", json={"question": "   "})  # blank input
    assert response.status_code == 422  # validation error
    assert agent.max_active == 0  # the agent was not reached


def test_ask_streams_final_event():  # the stream ends with the final event
    """The SSE body carries a status frame and then a final frame with the answer."""
    response = make_client().post("/api/ask", json={"question": "Who is Rama?"})  # ask
    assert response.status_code == 200  # accepted
    assert response.headers["content-type"].startswith("text/event-stream")  # SSE media type
    assert "event: status" in response.text  # progress frame present
    assert response.text.index("event: status") < response.text.index("event: final")  # final comes last
    assert "Ayodhya 12:4" in response.text  # the answer data is in the final frame


def test_passage_unknown_id_is_404():  # unknown ids are not found
    """An id the lookup does not know gives 404; a known id gives its text."""
    client = make_client()  # default lookup
    assert client.get("/api/passage/Nowhere 1:1").status_code == 404  # unknown
    known = client.get("/api/passage/Ayodhya 12:4")  # known
    assert known.status_code == 200  # found
    assert known.json()["text"] == "Rama left Ayodhya."  # its text


def test_asks_are_serialised():  # review focus 5
    """Two simultaneous asks both finish, and never run inside the agent together."""
    agent = FakeAgent(pause=0.2)  # long enough to overlap if unguarded
    client = make_client(agent)  # app with the slow agent

    def ask(_):  # one request
        """Send one question and return the status code."""
        return client.post("/api/ask", json={"question": "Who is Sita?"}).status_code  # status of the reply

    with ThreadPoolExecutor(max_workers=2) as pool:  # two clients at once
        codes = list(pool.map(ask, range(2)))  # run both
    assert codes == [200, 200]  # both answered
    assert agent.max_active == 1  # never two in the agent at once


def test_passage_range_returns_every_paragraph():  # range citations open too
    """A range gives all its paragraphs, and an unknown or reversed range is 404."""
    texts = {"Yuddha 9:9": "first", "Yuddha 9:10": "second"}  # invented paragraphs
    client = make_client(lookup=texts.get)  # dictionary as the source
    assert client.get("/api/passage/Yuddha 9:9-10").json()["text"] == "first\n\nsecond"  # both, in order
    assert client.get("/api/passage/Yuddha 9:9-11").status_code == 404  # one is missing
    assert client.get("/api/passage/Yuddha 9:10-9").status_code == 404  # wrong way round


class BrokenAgent:  # fails after the stream has started
    """Yields one status event and then raises."""

    def __init__(self, error):  # exception to raise
        self.error = error  # kept for the call

    def stream(self, question, kanda=None, conversation=None, quick=False, picture=None, thoughtful=False, language=None):  # mirrors TranslatorAgent.stream
        """Start normally and then fail."""
        yield "status", "working"  # the reply has begun
        raise self.error  # as a model failure would


def test_failure_while_answering_is_reported_to_the_page():  # no endless waiting
    """The stream ends with an error event, without internal details, and the next question still works."""
    from ramayana_rag.llm.errors import LLMUnavailableError  # model server down
    down = make_client(BrokenAgent(LLMUnavailableError("refused"))).post("/api/ask", json={"question": "q"}).text  # unreachable
    other = make_client(BrokenAgent(ValueError("secret path"))).post("/api/ask", json={"question": "q"}).text  # anything else
    assert "event: error" in down and "Start Ollama" in down  # tells the user what to do
    assert "event: error" in other and "secret path" not in other  # details stay in the log
    assert "event: final" in make_client().post("/api/ask", json={"question": "q"}).text  # the lock was released


def test_chapter_returns_every_paragraph():  # reading on from a citation
    book = {"Bala 2:1": "one", "Bala 2:2": "two"}  # a chapter of two paragraphs
    api = make_client(lookup=book.get)  # nothing else exists
    assert api.get("/api/chapter/Bala 2").json() == {"place": "Bala 2", "paragraphs": ["one", "two"]}  # in order
    assert api.get("/api/chapter/Bala 3").status_code == 404  # no such chapter


def test_status_says_when_a_question_is_being_answered():  # the note writer gives way
    seen = []  # what the status said meanwhile
    class Nosy(FakeAgent):  # looks at the status while it works
        """Asks for the status in the middle of an answer."""

        def stream(self, question, kanda=None, conversation=None, quick=False, picture=None, thoughtful=False, language=None):  # same shape as the others
            """Record the status, then answer."""
            seen.append(api.get("/api/status").json()["busy"])  # during the answer
            yield from super().stream(question)  # the usual events
    api = make_client(Nosy())  # app around it
    api.post("/api/ask", json={"question": "Who is Rama?"})  # one question
    assert seen == [True] and api.get("/api/status").json()["busy"] is False  # only while answering


@pytest.mark.parametrize("body, status", [({"question": " "}, 422), ({"picture": "bm90IGEgcGljdHVyZQ=="}, 422), ({"picture": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"}, 200)])  # nothing, something else, and a PNG
def test_a_question_or_a_usable_picture_is_needed(body, status):  # checked before any work
    assert make_client(FakeAgent()).post("/api/ask", json=body).status_code == status  # refused or accepted


def test_a_recording_becomes_text_or_a_reason():  # spoken questions
    def hear(recording):  # stands in for the listener
        if recording != b"RIFF":  # anything else
            raise CannotListen("I did not hear any words.")  # with a reason
        return "Who was Manthara?"  # understood
    api = TestClient(create_app(FakeAgent(), lambda: {}, lambda place: None, hear), base_url=HERE)  # with ears
    good, silent, broken = (api.post("/api/hear", json={"recording": text}) for text in ("UklGRg==", "AAAA", "?"))  # RIFF, zeros, and no base64
    assert good.json() == {"text": "Who was Manthara?"} and (silent.status_code, silent.json()["detail"]) == (422, "I did not hear any words.")  # words, or why not
    assert broken.status_code == 422 and make_client().post("/api/hear", json={"recording": "UklGRg=="}).status_code == 422  # unusable, and an engine without ears


def test_the_switch_of_the_model():  # the page moves it
    tried = []  # what was wanted
    def choose(wanted):  # stands in for the real switch
        tried.append(wanted)  # remember
        return wanted == "local", "words"  # OpenAI does not work here
    api = TestClient(create_app(FakeAgent(), lambda: {}, lambda place: None, choose=choose), base_url=HERE)  # with a switch
    assert api.post("/api/model", json={"model": "openai"}).json() == {"done": False, "message": "words"}  # with the reason
    assert api.post("/api/model", json={"model": "local"}).json()["done"] and tried == ["openai", "local"]  # switched
    assert api.post("/api/model", json={"model": "cloudflare"}).status_code == 200 and tried[-1] == "cloudflare"  # the third one
    assert api.post("/api/model", json={"model": "other"}).status_code == 422 and len(tried) == 3  # unknown models are not tried
    assert make_client().post("/api/model", json={"model": "openai"}).json()["done"] is False  # an engine without a switch


def test_the_advice_of_the_model_reaches_the_page():  # such as an empty account
    from ramayana_rag.llm.errors import LLMUnavailableError  # with advice
    text = make_client(BrokenAgent(LLMUnavailableError("429", "There is no credit left."))).post("/api/ask", json={"question": "q"}).text  # ask
    assert "There is no credit left." in text and "Ollama" not in text  # the right advice


def test_only_this_computer_is_answered():  # a foreign page may pretend to be this address
    assert make_client().get("/api/status", headers={"Host": "evil.example"}).status_code == 400  # refused
    assert all(make_client().get("/api/status", headers={"Host": name}).status_code == 200 for name in ("127.0.0.1:8001", "localhost:8001"))  # the page and the browser


def test_a_question_has_a_greatest_length():  # the model could not read it
    refused = make_client().post("/api/ask", json={"question": "why " * 501})  # just too long
    assert refused.status_code == 422 and "too long" in refused.json()["detail"][0]["msg"]  # with the reason
    assert make_client().post("/api/ask", json={"question": "why " * 500}).status_code == 200  # still accepted


def test_the_language_reaches_the_team_and_must_be_known():  # chosen on the page
    seen = []  # filled by the fake
    class Listening(FakeAgent):  # remembers the language
        """Records the language it was asked for."""

        def stream(self, question, kanda=None, conversation=None, quick=False, picture=None, thoughtful=False, language=None):  # same shape as the others
            """Remember the language and answer as usual."""
            seen.append(language)  # as it arrived
            yield from super().stream(question)  # the usual events
    api = make_client(Listening())  # with this team
    assert api.post("/api/ask", json={"question": "राम कौन हैं?", "language": "hi"}).status_code == 200 and seen == ["hi"]  # passed on
    assert api.post("/api/ask", json={"question": "Who?", "language": "xx"}).status_code == 422 and seen == ["hi"]  # refused


def test_a_full_line_is_said_at_once_and_waiting_readers_know_their_place():  # many people at the same time
    from ramayana_rag.api.routes import FULL  # what is said
    from ramayana_rag.resilience.line import WaitingLine  # one question after the other
    agent = FakeAgent(pause=0.4)  # each takes a moment
    api = TestClient(create_app(agent, lambda: {"index_ready": True, "ollama_ok": True}, lambda place: None, line=WaitingLine(3)), base_url=HERE)  # three at most
    def ask(number):  # one reader
        time.sleep(number * 0.05)  # one after the other
        return api.post("/api/ask", json={"question": f"Question {number}?"}).text  # the whole reply
    with ThreadPoolExecutor(5) as pool:  # five readers
        replies = list(pool.map(ask, range(5)))  # at the same time
    assert [("event: final" in reply, FULL in reply) for reply in replies] == [(True, False)] * 3 + [(False, True)] * 2 and agent.max_active == 1  # three answers, two refusals
    assert "Waiting for 1 other question" in replies[1] and "Waiting for 2 other questions" in replies[2] and "Waiting for 1 other question" in replies[2]  # moving up
    assert "event: final" in ask(0) and api.get("/api/status").json()["in_line"] == 0  # free again


def test_a_question_that_takes_too_long_is_stopped_and_the_reader_is_told():  # it must not block all others
    from ramayana_rag.api.routes import TOO_LONG  # what is said
    from ramayana_rag.llm.stopping import stoppable  # around every call of a model
    class Slow(FakeAgent):  # never ends
        """Asks the model again and again."""

        def stream(self, *asked):  # same shape as the others
            """Work until somebody stops it."""
            while True:  # for ever
                with stoppable():  # a call of the model
                    time.sleep(0.02)  # a moment
                yield "partial", "1. Something"  # and goes on
    api = TestClient(create_app(Slow(), lambda: {}, lambda place: None, longest_answer=0.2), base_url=HERE)  # a short time
    began = time.time()  # now
    assert TOO_LONG in api.post("/api/ask", json={"question": "Why?"}).text and time.time() - began < 3  # stopped, with the reason


def test_the_engine_does_not_describe_itself():  # nobody needs its plan
    assert {make_client().get(path).status_code for path in ("/docs", "/redoc", "/openapi.json")} == {404}  # not there
