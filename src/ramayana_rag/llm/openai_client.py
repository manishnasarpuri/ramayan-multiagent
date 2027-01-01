"""Chat client for OpenAI, used only when the reader has switched to it.

Takes the place of the local model. The question, pictures and the paragraphs that were found leave this computer.
"""
import json  # decodes the pieces of a streamed reply
import os  # a key may be set for one start
import re  # finds the key in the file
from contextlib import contextmanager  # one place for every failure
from pathlib import Path  # location of the private file
from typing import Callable, Iterator  # types of the key reader and the pieces

import httpx  # HTTP client

from ramayana_rag.lines import whole_lines  # splits a reply
from ramayana_rag.llm.errors import LLMUnavailableError, ReplyCut  # what every failure becomes
from ramayana_rag.llm.stopping import stoppable  # the reader may click Stop

ADDRESS = "https://api.openai.com/v1/chat/completions"  # the only address the key is sent to
KEY_NAME = "OPENAI_API_KEY"  # in the environment or the private file
MAX_REPLY_TOKENS = 16000  # reasoning and answer together; the reasoning is paid for but not shown
ANSWER_TIMEOUT = 240.0  # seconds without any news before giving up
TEST_TIMEOUT = 30.0  # seconds for the connection test


def read_key(file: Path, name: str = KEY_NAME) -> str:  # called for every request, so a new key works at once
    """Return the key with this name from the environment or the private file, or nothing."""
    line = rf"^[ \t]*(?:export[ \t]+)?{name}[ \t]*=[ \t]*(.*?)[ \t\r]*$"  # one line of the file
    found = re.search(line, file.read_text(encoding="utf-8"), re.MULTILINE) if file.exists() else None  # perhaps it is there
    return os.environ.get(name, "").strip() or (found[1].strip("\"' ") if found else "")  # the environment comes first


class OpenAIChatModel:  # implements the ChatModel protocol
    """Sends chat requests to OpenAI."""

    SERVICE, KEY_NAME = "OpenAI", KEY_NAME  # for the sentences to the reader
    NO_KEY = f"There is no OpenAI key yet. Write {KEY_NAME}=your-key in the file .env in the project folder, then try again."  # what to do

    def __init__(self, model: str, key: Callable[[], str], effort: str = "low", transport: httpx.BaseTransport | None = None) -> None:  # name, key reader, reasoning effort, and a pretended server in tests
        """Keep what every request needs; the key itself is not kept."""
        self._model, self._key, self._effort, self._transport = model, key, effort, transport  # nothing is sent yet

    def _address(self) -> str:  # another company has another one
        """Return where requests are sent."""
        return ADDRESS  # always the same

    @staticmethod  # needs no instance state
    def _message(message: dict) -> dict:  # Ollama and OpenAI write pictures differently
        """Return a message with its pictures in the form OpenAI expects."""
        if not message.get("images"):  # words only
            return {"role": message["role"], "content": message["content"]}  # the same for both
        pictures = [{"type": "image_url", "image_url": {"url": f"data:image/{'jpeg' if picture.startswith('/9j/') else 'png'};base64,{picture}"}} for picture in message["images"]]  # known by its first letters
        return {"role": message["role"], "content": [{"type": "text", "text": message["content"]}, *pictures]}  # words, then pictures

    def _payload(self, messages: list[dict], json_mode: bool, stream: bool) -> dict:  # one request
        """Return the body of a request; no temperature, because reasoning models refuse it."""
        payload = {"model": self._model, "messages": [self._message(message) for message in messages], "stream": stream, "store": False,  # not kept as a conversation at OpenAI
                   "max_completion_tokens": MAX_REPLY_TOKENS}  # a limit on the cost
        if not self._model.startswith("gpt-4"):  # older models such as gpt-4o-mini do not reason
            payload["reasoning_effort"] = self._effort  # little thinking
        return {**payload, "response_format": {"type": "json_object"}} if json_mode else payload  # structured when wanted

    def _refused(self, status: int, code: str) -> LLMUnavailableError:  # the server said no
        """Return the error for a refusal, explained in our own words because OpenAI's message may repeat a part of the key."""
        if status == 401:  # wrong or deleted
            advice = f"OpenAI refused the key. Check {KEY_NAME} in the file .env."  # what to do
        elif status in (403, 404):  # not for this key
            advice = f"This key cannot use the model {self._model}. Check the model's name and the rights of the key at OpenAI."  # what to do
        elif code in ("insufficient_quota", "billing_hard_limit_reached"):  # nothing left to spend
            advice = "There is no credit left at OpenAI. Add credit there, or use the local model."  # what to do
        elif status == 429:  # too fast
            advice = "OpenAI is getting too many requests from this key. Wait a minute and try again."  # what to do
        elif status >= 500:  # not our fault
            advice = "OpenAI has a problem at the moment. Try again later, or use the local model."  # what to do
        else:  # should not happen
            advice = f"OpenAI did not accept the request (error {status}). Use the local model for now."  # what to do
        return LLMUnavailableError(f"OpenAI answered {status} {code}", advice)  # detail and advice

    @contextmanager  # used by all three ways to ask
    def _reply(self, payload: dict, timeout: float) -> Iterator[httpx.Response]:  # an open reply
        """Send a request and hand over the reply; every failure becomes one kind of error."""
        key = self._key()  # read again each time
        if not key:  # nothing to show
            raise LLMUnavailableError("no key", self.NO_KEY)  # nothing is sent
        address = self._address()  # where to
        try:  # the internet may be gone
            with stoppable() as extra, httpx.Client(transport=self._transport, timeout=timeout) as web, web.stream("POST", address, json=payload, headers={"Authorization": f"Bearer {key}"}, extensions=extra) as response:  # closed in any case
                if not response.is_success:  # refused
                    response.read()  # the reason
                    raise self._refused(response.status_code, self._code(response))  # in plain words
                yield response  # let the caller read
        except (httpx.HTTPError, UnicodeEncodeError) as error:  # no connection, too slow, or a key with impossible letters
            advice = f"{self.SERVICE} cannot be reached. Check the internet connection, or use the local model." if isinstance(error, httpx.HTTPError) else f"The {self.SERVICE} key holds letters that cannot be right. Check {self.KEY_NAME} in the file .env."  # what to do
            raise LLMUnavailableError(type(error).__name__, advice) from error  # without the request, which holds the key

    @staticmethod  # needs no instance state
    def _code(response: httpx.Response) -> str:  # short name of an error
        """Return OpenAI's name for the error, or nothing."""
        try:  # usually JSON
            return str(response.json()["error"].get("code") or "")  # such as insufficient_quota
        except (ValueError, KeyError, TypeError, AttributeError):  # something else
            return ""  # the status must do

    def chat(self, role: str, messages: list[dict], json_mode: bool) -> str:  # one model call
        """Return the whole reply."""
        with self._reply(self._payload(messages, json_mode, stream=False), ANSWER_TIMEOUT) as response:  # ask
            response.read()  # all of it
            return response.json()["choices"][0]["message"]["content"] or ""  # its text

    def stream(self, role: str, messages: list[dict]) -> Iterator[str]:  # one model call, piece by piece
        """Yield the reply while it is being written; closing this stops the request."""
        with self._reply(self._payload(messages, json_mode=False, stream=True), ANSWER_TIMEOUT) as response:  # ask
            for line in whole_lines(response.iter_text()):  # one event per line
                if not line.startswith("data:") or line[5:].strip() == "[DONE]":  # blank, or the end
                    continue  # no text in it
                piece = json.loads(line[5:])  # one piece
                if piece.get("error"):  # it failed after a good start
                    raise self._refused(500, str(piece["error"].get("code") or ""))  # not a finished answer
                for choice in piece.get("choices", []):  # one, or none in the last piece
                    yield choice.get("delta", {}).get("content") or ""  # its text
                    if choice.get("finish_reason") in ("length", "content_filter"):  # stopped before it was finished
                        raise ReplyCut  # the end is missing

    def test(self) -> None:  # before the reader may switch
        """Ask for one word. This shows that the internet, the key, the model and the credit are all in order; it raises when one is not."""
        with self._reply(self._payload([{"role": "user", "content": "Reply with the word pong."}], json_mode=False, stream=False), TEST_TIMEOUT) as response:  # costs a small part of a cent
            response.read()  # a good reply is enough, whatever it says
