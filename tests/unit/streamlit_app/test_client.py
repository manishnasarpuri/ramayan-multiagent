"""Tests for the helper functions behind the Streamlit page."""
import httpx  # replies without a server
import pytest  # expects a failure

from ramayana_rag.streamlit_app import client  # module under test
from ramayana_rag.streamlit_app.client import flowing, problems, read_events  # functions under test


def test_events_are_read_in_order():  # same format as the web API sends
    lines = ["event: status", 'data: {"text": "Searching"}', "", "event: final", 'data: {"text": "Done"}', ""]  # two events
    assert list(read_events(lines)) == [("status", {"text": "Searching"}), ("final", {"text": "Done"})]  # name and data


def test_printed_lines_flow():  # scanned text is broken into short lines
    assert flowing("Rama went to\nthe for-\nest.\n\nSita followed.") == "Rama went to the forest.\n\nSita followed."  # paragraphs stay apart


def test_engine_that_is_down_is_reported():  # nothing listens on this port
    assert problems("http://127.0.0.1:9") == ["The app's engine is not reachable."]  # one clear sentence


def test_nothing_breaks_without_the_engine():  # nothing listens on this port
    nowhere = "http://127.0.0.1:9"  # no engine
    assert not client.running(nowhere) and client.fetch_passage(nowhere, "Bala 1:1") is None and client.fetch_chapter(nowhere, "Bala 1") == []  # empty, but no error


def test_fetch_chapter(monkeypatch):  # whole chapter, or nothing
    replies = {"Bala 2": httpx.Response(200, json={"place": "Bala 2", "paragraphs": ["one\nline", "two"]})}  # known chapter
    monkeypatch.setattr(client.httpx, "get", lambda url, timeout: replies.get(url.rsplit("/", 1)[1], httpx.Response(404)))  # no server
    assert client.fetch_chapter("http://x", "Bala 2") == ["one line", "two"] and client.fetch_chapter("http://x", "Bala 999") == []  # lines joined; unknown is empty


def test_quick_state(monkeypatch):  # ready, on the way, or no engine
    status = {"quick_ready": False, "chapters_noted": 3, "chapters": 7}  # on the way
    monkeypatch.setattr(client.httpx, "get", lambda url, timeout: httpx.Response(200, json=status))  # no server
    assert client.quick_state("http://x") == (False, "Getting ready: 3 of 7 chapters")  # how far
    status["quick_ready"] = True  # finished
    assert client.quick_state("http://x")[0]  # can be used


def test_the_switch_of_the_model(monkeypatch):  # position, result, and an engine that does not answer
    status = {"index_ready": True, "ollama_ok": False, "model": "openai", "model_name": "gpt"}  # Ollama is not needed now
    monkeypatch.setattr(client.httpx, "get", lambda url, timeout: httpx.Response(200, json=status))  # no server
    assert client.model_state("http://x") == ("openai", "gpt") and client.problems("http://x") == []  # so nothing is wrong
    status["model"] = "local"  # now it is
    assert client.problems("http://x") == ["The model server is not reachable. Start Ollama."]  # say so
    del status["model"]  # an older engine
    assert client.model_state("http://x") == ("", "")  # unknown
    request = httpx.Request("POST", "http://x")  # needed by the reply
    replies = [httpx.Response(200, json={"done": True, "message": "ok"}, request=request), httpx.Response(404, json={}, request=request)]  # good, and an older engine
    monkeypatch.setattr(client.httpx, "post", lambda url, json, timeout: replies.pop(0))  # no server
    assert client.choose_model("http://x", "openai") == (True, "ok") and not client.choose_model("http://x", "openai")[0]  # both


@pytest.mark.parametrize("reply", [httpx.Response(404, text="not here"), httpx.Response(200, json=[]), httpx.Response(404, json={"detail": "Not Found"})])  # other programs on the same port
def test_another_program_on_the_port_is_named(monkeypatch, reply):  # instead of a technical error
    monkeypatch.setattr(client.httpx, "get", lambda url, timeout: reply)  # no server
    assert client.problems("http://x:8001") == [client.TAKEN] and "8001" in client.TAKEN  # what is wrong
    assert client.quick_state("http://x:8001")[0] is False and client.model_state("http://x:8001") == ("", "")  # nothing breaks


def test_the_reason_for_a_refused_question_is_passed_on(monkeypatch):  # and not "the engine is not reachable"
    reply = {"detail": [{"msg": "Value error, The question is too long."}]}  # as the engine says it
    transport = httpx.MockTransport(lambda request: httpx.Response(422, json=reply))  # no server
    monkeypatch.setattr(client.httpx, "stream", lambda method, url, json, timeout: httpx.Client(transport=transport).stream(method, url, json=json))  # the same way
    with pytest.raises(client.NotAccepted, match="^The question is too long.$"):  # in plain words
        list(client.stream_answer("http://x", "q", None, "c"))  # ask


def test_an_answer_may_hold_any_sign():  # also those at which Python would split a line
    from ramayana_rag.api.streaming import format_event  # what the engine sends
    text = "one\u2028two\x85three"  # two rare signs
    assert list(read_events(format_event("final", {"text": text}).splitlines())) == [("final", {"text": text})]  # unchanged


def test_a_hanging_engine_does_not_hold_up_the_page(monkeypatch):  # every drawing asks several times
    asked = []  # real requests
    def hanging(url, timeout):  # no answer in time
        asked.append(url)  # one more
        raise httpx.ReadTimeout("slow")  # after five seconds in reality
    monkeypatch.setattr(client.httpx, "get", hanging)  # no server
    for _ in range(4):  # four drawings
        assert client.problems("http://x") == [client.NOT_REACHABLE] and client.quick_state("http://x")[0] is False and client.fetch_passage("http://x", "Bala 1:1") is None  # said, and nothing breaks
    assert len(asked) == 3  # then it is left alone
    monkeypatch.setattr(client.httpx, "get", lambda url, timeout: httpx.Response(200, json={"index_ready": True, "ollama_ok": True}))  # it is back
    assert client.running("http://x") and client.problems("http://x") == []  # noticed


@pytest.mark.parametrize("status, answer", [({"hosted": True}, True), ({"hosted": False}, False), ({}, False)])  # the last one is an engine from before there was an internet mode
def test_the_engine_says_whether_it_is_for_visitors(monkeypatch, status, answer):  # asked before the page starts
    monkeypatch.setattr(client, "_status", lambda base: status)  # its report
    assert client.for_visitors("http://x") is answer  # as it says


def test_an_engine_that_does_not_say_its_mode_fits_neither(monkeypatch):  # it has just stopped
    def broken(base):  # no answer
        """Fail as httpx does."""
        raise httpx.ConnectError("refused")  # nobody there
    monkeypatch.setattr(client, "_status", broken)  # from now on
    assert client.for_visitors("http://x") is None  # neither yes nor no
