"""Tests for OllamaChatModel using a fake HTTP post function."""
import threading  # runs two callers at once
import time  # gives the fake call a measurable duration

import httpx  # errors of the transport
import pytest  # test runner helpers

from ramayana_rag.domain.protocols import ChatModel  # interface the client must satisfy
from ramayana_rag.llm.errors import LLMUnavailableError, ModelFailedError, ReplyCut  # error raised when Ollama is down
from ramayana_rag.llm.ollama_client import OllamaChatModel  # class under test

MESSAGES = [{"role": "user", "content": "hello"}]  # a minimal chat history


class FakePost:  # stands in for the real HTTP post function
    """Records each call and returns a canned Ollama reply."""

    def __init__(self, delay=0.0, error=None):  # configure timing and failure
        self.calls = []  # (url, payload) pairs seen
        self.spans = []  # (start, end) times of each call
        self.delay = delay  # seconds each call takes
        self.error = error  # exception to raise, if any

    def __call__(self, url, payload):  # same shape as the real function
        start = time.monotonic()  # note when the call began
        self.calls.append((url, payload))  # remember what was sent
        if self.error:  # simulate a failure
            raise self.error  # surface it to the client
        time.sleep(self.delay)  # pretend the model is working
        self.spans.append((start, time.monotonic()))  # note when it ended
        return {"message": {"content": "reply"}}  # Ollama chat response shape


def make(post):  # builds a client around a fake
    """Return a client wired to the fake post."""
    return OllamaChatModel(post, "gen-model", "judge-model")  # fixed model names


def test_implements_chat_model_protocol():  # Liskov: usable wherever ChatModel is
    """The client satisfies the ChatModel protocol."""
    assert isinstance(make(FakePost()), ChatModel)  # structural check


def test_generator_role_uses_generator_model():  # role to model mapping
    """The generator role sends the generator model name."""
    post = FakePost()  # fake transport
    assert make(post).chat("generator", MESSAGES, False) == "reply"  # returns the content
    assert post.calls[0][1]["model"] == "gen-model"  # payload names the generator
    assert post.calls[0][1]["stream"] is False  # non-streaming request


def test_judge_role_uses_judge_model():  # role to model mapping
    """The judge role sends the judge model name."""
    post = FakePost()  # fake transport
    make(post).chat("judge", MESSAGES, False)  # one judge call
    assert post.calls[0][1]["model"] == "judge-model"  # payload names the judge


def test_json_mode_sets_format_field():  # structured output switch
    """json_mode adds format=json and plain mode leaves it out."""
    post = FakePost()  # fake transport
    client = make(post)  # client under test
    client.chat("generator", MESSAGES, True)  # json call
    client.chat("generator", MESSAGES, False)  # plain call
    assert post.calls[0][1]["format"] == "json"  # json mode sets the field
    assert "format" not in post.calls[1][1]  # plain mode omits it


def test_calls_never_overlap():  # the shared lock serialises calls
    """Two threads calling at once run one after the other."""
    post = FakePost(delay=0.05)  # slow enough to overlap without a lock
    client = make(post)  # one shared client
    threads = [threading.Thread(target=client.chat, args=("generator", MESSAGES, False)) for _ in range(2)]  # two callers
    for t in threads:  # start both together
        t.start()  # begin the call
    for t in threads:  # wait for both
        t.join()  # block until done
    first, second = sorted(post.spans)  # order spans by start time
    assert first[1] <= second[0]  # first ended before second began


def test_connection_error_becomes_unavailable_error():  # friendly failure
    """A connection failure is reported as LLMUnavailableError naming Ollama."""
    client = make(FakePost(error=ConnectionError("refused")))  # transport that fails
    with pytest.raises(LLMUnavailableError, match="Ollama"):  # message names Ollama
        client.chat("generator", MESSAGES, False)  # triggers the failure


def test_failure_releases_the_lock():  # no deadlock after an error
    """After a failed call the lock is free again."""
    from ramayana_rag.llm.model_lock import MODEL_LOCK  # the shared lock
    client = make(FakePost(error=ConnectionError("refused")))  # transport that fails
    with pytest.raises(LLMUnavailableError):  # the call fails
        client.chat("judge", MESSAGES, False)  # triggers the failure
    result = []  # outcome of the attempt from another thread
    def take_from_other_thread():  # a reentrant lock held by this thread would still look free here
        got = MODEL_LOCK.acquire(timeout=2)  # try to take it from another thread
        if got:  # it was free
            MODEL_LOCK.release()  # give it back
        result.append(got)  # record the outcome
    worker = threading.Thread(target=take_from_other_thread)  # run the attempt elsewhere
    worker.start()  # begin
    worker.join()  # wait for it
    assert result == [True]  # another thread could take the lock, so it was released


def test_unknown_role_is_rejected():  # guards against typos
    """An unknown role raises ValueError and makes no call."""
    post = FakePost()  # fake transport
    with pytest.raises(ValueError):  # bad role
        make(post).chat("poet", MESSAGES, False)  # unknown role
    assert post.calls == []  # nothing was sent


def test_thinking_is_turned_off_for_every_call():  # speed: skip the hidden reasoning trace
    """Every request asks Ollama to skip the model's thinking step."""
    post = FakePost()  # fake transport
    client = make(post)  # client under test
    client.chat("generator", MESSAGES, False)  # answer call
    client.chat("judge", MESSAGES, True)  # judge call
    assert all(call[1]["think"] is False for call in post.calls)  # both requests disable thinking


def test_model_stays_loaded_between_calls():  # avoids reloading the model between questions
    """Every request asks Ollama to keep the model in memory."""
    post = FakePost()  # fake transport
    client = make(post)  # client under test
    client.chat("generator", MESSAGES, False)  # one call
    assert post.calls[0][1]["keep_alive"] == -1  # keep the model loaded indefinitely


def test_prompt_over_the_context_is_refused_without_a_call():  # guards against silent truncation
    """A prompt estimated above the context window raises and sends nothing."""
    post = FakePost()  # fake transport that would record any call
    client = OllamaChatModel(post, "gen-model", "judge-model", context_tokens=8192)  # small window for the test
    too_long = [{"role": "user", "content": "x" * (4500 * 3)}]  # about 4,500 tokens, more than the window minus the reply room
    with pytest.raises(ValueError):  # refused up front
        client.chat("generator", too_long, False)  # the call
    assert post.calls == []  # nothing was sent to the server


def test_context_size_is_sent_with_every_request():  # the window is requested, not left at the server default
    """The payload carries num_ctx equal to the configured window."""
    post = FakePost()  # fake transport
    client = OllamaChatModel(post, "gen-model", "judge-model", context_tokens=16384)  # configured window
    client.chat("generator", MESSAGES, False)  # one call
    assert post.calls[0][1]["options"] == {"num_ctx": 16384, "temperature": 0, "num_predict": 4000}  # the window travels with the request, and replies are repeatable


def test_reasoning_is_used_only_for_written_answers():  # short structured replies stay fast
    """The effort level is sent for plain generator calls and not for JSON or judge calls."""
    post = FakePost()  # fake transport
    client = OllamaChatModel(post, "gen-model", "judge-model", generator_think="low")  # low effort
    client.chat("generator", MESSAGES, False)  # an answer
    client.chat("generator", MESSAGES, True)  # a plan
    client.chat("judge", MESSAGES, False)  # a verdict
    assert [call[1]["think"] for call in post.calls] == ["low", False, False]  # only the answer reasons
    OllamaChatModel(post, "gen-model", "judge-model", generator_think="on").chat("generator", MESSAGES, False)  # a model with a simple switch
    assert post.calls[-1][1]["think"] is True  # sent as a switch, not as a word


def test_stream_yields_pieces_and_asks_for_a_stream():  # replies shown while they are written
    """The pieces arrive in order and the request asks the server to stream."""
    seen = []  # payloads sent
    def pieces(url, payload):  # stands in for the streaming transport
        seen.append(payload)  # remember the request
        yield from ({"message": {"content": text}} for text in ("Ra", "ma"))  # two pieces
        yield {"done": True}  # closing line without text
    client = OllamaChatModel(FakePost(), "gen-model", "judge-model", http_stream=pieces)  # client under test
    assert "".join(client.stream("generator", MESSAGES)) == "Rama"  # whole reply
    assert seen[0]["stream"] is True and seen[0]["model"] == "gen-model"  # the right request


def test_stream_failure_becomes_unavailable_error():  # friendly failure
    """A lost connection while streaming is reported like any other."""
    def broken(url, payload):  # transport that fails after one piece
        yield {"message": {"content": "Ra"}}  # first piece
        raise ConnectionError("lost")  # then nothing
    client = OllamaChatModel(FakePost(), "gen-model", "judge-model", http_stream=broken)  # client under test
    with pytest.raises(LLMUnavailableError, match="Ollama"):  # message names Ollama
        list(client.stream("generator", MESSAGES))  # read until it fails


def test_an_error_inside_the_reply_is_a_failure():  # for example when memory runs out
    """Half an answer is not taken for a whole one."""
    def broken(url, payload):  # transport that reports a failure in its own words
        yield {"message": {"content": "1. Ra"}}  # it began well
        yield {"error": "model runner has unexpectedly stopped"}  # as Ollama reports it
    client = OllamaChatModel(FakePost(), "gen-model", "judge-model", http_stream=broken)  # client under test
    with pytest.raises(ModelFailedError) as failure:  # one kind of error
        list(client.stream("generator", MESSAGES))  # read until it fails
    assert "unexpectedly stopped" in str(failure.value) and "memory" in failure.value.advice  # details for developers, advice for the reader


@pytest.mark.parametrize("status, words", [(404, "ollama pull gen-model"), (500, "memory")])  # model missing, model broken
def test_a_refused_request_is_explained(status, words):  # whole and streamed
    """The reader learns what to do."""
    refusal = httpx.HTTPStatusError("no", request=httpx.Request("POST", "http://x"), response=httpx.Response(status))  # as httpx raises it
    def refused(url, payload):  # transport that is refused at once
        raise refusal  # nothing arrives
        yield  # makes it a generator
    client = OllamaChatModel(FakePost(error=refusal), "gen-model", "judge-model", http_stream=refused)  # client under test
    for ask in (lambda: client.chat("generator", MESSAGES, False), lambda: list(client.stream("generator", MESSAGES))):  # both ways
        with pytest.raises(ModelFailedError) as failure:  # one kind of error
            ask()  # try it
        assert words in failure.value.advice  # plain words


def test_a_reply_without_its_end_is_noticed():  # the greatest length was reached
    """What arrived is handed over first, then the cut is reported."""
    client = OllamaChatModel(FakePost(), "gen-model", "judge-model", http_stream=lambda url, payload: iter([{"message": {"content": "1. Ra"}, "done": True, "done_reason": "length"}]))  # client under test
    pieces = client.stream("generator", MESSAGES)  # not started yet
    assert next(pieces) == "1. Ra"  # this much arrived
    with pytest.raises(ReplyCut):  # and then
        next(pieces)  # nothing more
