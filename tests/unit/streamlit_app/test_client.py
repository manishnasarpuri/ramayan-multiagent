"""Tests for the helper functions behind the Streamlit page."""
import httpx  # replies without a server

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
