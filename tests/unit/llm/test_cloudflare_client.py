"""Tests for the Cloudflare client, with a pretended server; nothing is sent over the network."""
import json  # reads what was sent

import httpx  # pretended server
import pytest  # expected errors

from ramayana_rag.llm.cloudflare_client import ACCOUNT_NAME, TOKEN_NAME, CloudflareChatModel  # class under test
from ramayana_rag.llm.errors import LLMUnavailableError  # what every failure becomes

ASK = [{"role": "user", "content": "Who is Rama?"}]  # a short prompt
ACCOUNT = "0123456789abcdef" * 2  # an invented account


def model(answer, account=ACCOUNT, token="test-token", **more):  # builds a client
    """Return a client whose server is a function."""
    return CloudflareChatModel("@cf/some/model", lambda: token, lambda: account, transport=httpx.MockTransport(answer), **more)  # no network


def failing(status: int, code: int):  # a server that refuses
    """Return a server that always gives this error."""
    return lambda request: httpx.Response(status, json={"errors": [{"code": code, "message": "secret detail"}], "success": False})  # as Cloudflare writes it


def test_a_reply_and_what_was_sent():  # one whole reply
    sent = []  # requests
    def answer(request):  # the server
        sent.append(request)  # keep it
        return httpx.Response(200, json={"choices": [{"message": {"content": "Rama"}}]})  # a reply
    assert model(answer).chat("generator", ASK, False) == "Rama" and model(answer, chance=0.5).chat("generator", ASK, True) == "Rama"  # its text
    first, second = (json.loads(request.content) for request in sent)  # what Cloudflare receives
    assert str(sent[0].url) == f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/v1/chat/completions" and sent[0].headers["authorization"] == "Bearer test-token"  # the right place
    assert first["model"] == "@cf/some/model" and first["temperature"] == 0 and second["temperature"] == 0.5 and second["response_format"] == {"type": "json_object"}  # the same answer every time, or a little chance
    assert first["chat_template_kwargs"] == {"enable_thinking": False} and first["store"] is False and "reasoning_effort" not in first  # thinking would use up the free amount


def test_a_reply_piece_by_piece():  # while it is written
    body = "".join(f"data: {json.dumps({'choices': [{'delta': {'content': piece}}]})}\n\n" for piece in ("Rama ", "left")) + "data: [DONE]\n\n"  # as a stream
    assert "".join(model(lambda request: httpx.Response(200, text=body)).stream("generator", ASK)) == "Rama left"  # put together


@pytest.mark.parametrize("status, code, words", [(429, 3036, "free amount"), (429, 4006, "free amount"), (429, 3040, "busy"), (401, 10000, TOKEN_NAME), (403, 10000, TOKEN_NAME), (404, 7003, ACCOUNT_NAME), (400, 7003, ACCOUNT_NAME), (400, 5007, "@cf/some/model"), (500, 1, "problem"), (400, 1, "did not accept")])  # what can go wrong
def test_every_refusal_is_explained(status, code, words):  # whole and streamed
    for call in (lambda m: m.chat("generator", ASK, False), lambda m: list(m.stream("generator", ASK)), lambda m: m.test()):  # all ways to ask
        with pytest.raises(LLMUnavailableError) as caught:  # one kind of error
            call(model(failing(status, code)))  # refused
        assert words in caught.value.advice and "secret detail" not in caught.value.advice and "OpenAI" not in caught.value.advice  # helpful, in our own words, and about the right company


@pytest.mark.parametrize("account, token", [("", "test-token"), (ACCOUNT, ""), ("../../evil", "test-token"), (ACCOUNT + "/x", "test-token")])  # one is missing, or the account would change the address
def test_nothing_is_sent_without_a_right_account_and_token(account, token):  # the token must not go anywhere else
    with pytest.raises(LLMUnavailableError) as caught:  # refused here
        model(lambda request: pytest.fail("something was sent"), account, token).test()  # must not happen
    assert ".env" in caught.value.advice and ACCOUNT_NAME in caught.value.advice  # what to do


def test_no_internet():  # nobody answers
    def offline(request):  # no connection
        raise httpx.ConnectError("offline")  # as httpx does
    with pytest.raises(LLMUnavailableError) as caught:  # the usual error
        model(offline).test()  # try
    assert "internet" in caught.value.advice and "Cloudflare" in caught.value.advice  # what to do


@pytest.mark.parametrize("status, code, words", [(429, 4006, "come back"), (429, 3040, "minute"), (503, 1, "minute"), (401, 10000, "person who gave you"), (404, 7003, "person who gave you")])  # what can go wrong
def test_visitors_read_nothing_about_files_and_keys(status, code, words):  # they have no .env and no local model
    for call in (lambda m: m.chat("generator", ASK, False), lambda m: list(m.stream("generator", ASK))):  # both ways
        with pytest.raises(LLMUnavailableError) as caught:  # the usual error
            call(model(failing(status, code), visitors=True))  # refused
        assert words in caught.value.advice and not any(word in caught.value.advice for word in (".env", "local model", TOKEN_NAME, ACCOUNT_NAME))  # what a visitor can do
    with pytest.raises(LLMUnavailableError) as missing:  # the owner forgot them
        model(failing(200, 0), token="", visitors=True).test()  # without a token
    assert "person who gave you" in missing.value.advice and ".env" not in missing.value.advice  # as above
