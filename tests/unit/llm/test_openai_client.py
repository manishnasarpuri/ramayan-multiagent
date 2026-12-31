"""Tests for the OpenAI client, with a pretended server; nothing is sent over the network."""
import json  # reads what was sent

import httpx  # pretended server
import pytest  # expected errors

from ramayana_rag.llm.errors import LLMUnavailableError, ReplyCut  # what every failure becomes
from ramayana_rag.llm.openai_client import OpenAIChatModel, read_key  # classes under test

ASK = [{"role": "user", "content": "Who is Rama?"}]  # a short prompt


def model(answer, key="test-key"):  # builds a client
    """Return a client whose server is a function."""
    return OpenAIChatModel("some-model", lambda: key, transport=httpx.MockTransport(answer))  # no network


def failing(status: int, code: str = "x"):  # a server that refuses
    """Return a server that always gives this error."""
    return lambda request: httpx.Response(status, json={"error": {"code": code, "message": "secret detail"}})  # as OpenAI writes it


def test_a_reply_and_what_was_sent():  # one whole reply
    sent = []  # requests
    def answer(request):  # the server
        sent.append(request)  # keep it
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})  # a reply
    assert model(answer).chat("generator", ASK, True) == "{}"  # its text
    body = json.loads(sent[0].content)  # what OpenAI receives
    assert sent[0].headers["authorization"] == "Bearer test-key" and str(sent[0].url) == "https://api.openai.com/v1/chat/completions"  # the right place
    assert body["model"] == "some-model" and body["store"] is False and body["response_format"] == {"type": "json_object"}  # nothing is kept as a conversation
    assert "temperature" not in body and "max_tokens" not in body  # reasoning models refuse these


def test_a_picture_is_sent_the_way_openai_expects():  # not as for Ollama
    sent = []  # requests
    def answer(request):  # the server
        sent.append(json.loads(request.content))  # keep it
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})  # a reply
    for picture in ("iVBORw0KGgo", "/9j/4AAQ"):  # PNG and JPEG
        model(answer).chat("generator", [{"role": "user", "content": "What is this?", "images": [picture]}], False)  # with a picture
    parts = [body["messages"][0]["content"] for body in sent]  # text and picture
    assert parts[0] == [{"type": "text", "text": "What is this?"}, {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgo"}}]  # both parts
    assert parts[1][1]["image_url"]["url"].startswith("data:image/jpeg;base64,") and "images" not in sent[0]["messages"][0]  # the other kind


def test_a_reply_piece_by_piece():  # while it is written
    lines = [{"choices": [{"delta": {"role": "assistant"}}]}, {"choices": [{"delta": {"content": "Rama "}}]}, {"choices": [{"delta": {"content": "left"}}]}, {"choices": []}]  # with pieces that hold no text
    body = "".join(f"data: {json.dumps(line)}\n\n" for line in lines) + "data: [DONE]\n\n"  # as a stream
    assert "".join(model(lambda request: httpx.Response(200, text=body)).stream("generator", ASK)) == "Rama left"  # put together


@pytest.mark.parametrize("reason", ["length", "content_filter"])  # both leave the end out
def test_a_reply_without_its_end_is_noticed(reason):  # not taken for a whole one
    body = "".join(f"data: {json.dumps(line)}\n\n" for line in [{"choices": [{"delta": {"content": "Rama le"}}]}, {"choices": [{"delta": {}, "finish_reason": reason}]}])  # as a stream
    pieces = model(lambda request: httpx.Response(200, text=body)).stream("generator", ASK)  # not started yet
    assert next(pieces) == "Rama le"  # this much arrived
    with pytest.raises(ReplyCut):  # and then
        list(pieces)  # nothing more


@pytest.mark.parametrize("status, code, words", [(401, "invalid_api_key", "key"), (404, "model_not_found", "some-model"), (429, "insufficient_quota", "credit"), (429, "rate_limit_exceeded", "minute"), (500, "server_error", "problem"), (400, "bad", "did not accept")])  # what can go wrong
def test_every_refusal_is_explained(status, code, words):  # whole and streamed
    for call in (lambda m: m.chat("generator", ASK, False), lambda m: list(m.stream("generator", ASK)), lambda m: m.test()):  # all ways to ask
        with pytest.raises(LLMUnavailableError) as caught:  # one kind of error
            call(model(failing(status, code)))  # refused
        assert words in caught.value.advice and "secret detail" not in caught.value.advice  # helpful, and in our own words


def test_an_error_in_the_middle_of_a_reply():  # after it began well
    body = 'data: {"choices": [{"delta": {"content": "Rama"}}]}\n\ndata: {"error": {"code": "server_error"}}\n\n'  # then a failure
    with pytest.raises(LLMUnavailableError):  # not taken for a finished answer
        list(model(lambda request: httpx.Response(200, text=body)).stream("generator", ASK))  # read it


def test_no_key_and_no_internet():  # before anything is sent
    def offline(request):  # no connection
        raise httpx.ConnectError("offline")  # as httpx does
    with pytest.raises(LLMUnavailableError) as missing:  # nothing to show
        model(offline, key="").test()  # without a key
    with pytest.raises(LLMUnavailableError) as unreachable:  # nobody answers
        model(offline).test()  # with a key
    assert ".env" in missing.value.advice and "internet" in unreachable.value.advice  # what to do


def test_the_key_is_read_from_the_file_each_time(tmp_path, monkeypatch):  # so no restart is needed
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)  # not in the environment
    file = tmp_path / ".env"  # the private file
    assert read_key(file) == ""  # not there yet
    file.write_text("OPENAI_API_KEY=\nOTHER=1\n", encoding="utf-8")  # nothing written behind it yet
    assert read_key(file) == ""  # the next line is not the key
    file.write_text('# a remark\nOTHER=1\nexport OPENAI_API_KEY = "abc" \n', encoding="utf-8")  # written by hand
    assert read_key(file) == "abc"  # without the marks
    monkeypatch.setenv("OPENAI_API_KEY", "def")  # set for this start
    assert read_key(file) == "def"  # comes first


def test_older_models_are_not_asked_to_reason():  # they may refuse the setting
    sent = []  # requests
    def answer(request):  # the server
        sent.append(json.loads(request.content))  # keep it
        return httpx.Response(200, json={})  # good enough for the test
    for name in ("gpt-4o-mini", "gpt-6-luna"):  # old and new
        OpenAIChatModel(name, lambda: "k", transport=httpx.MockTransport(answer)).test()  # one word
    assert "reasoning_effort" not in sent[0] and sent[1]["reasoning_effort"] == "low"  # only the new one
