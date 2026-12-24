"""Chat client for the local Ollama server.

Stages 3, 5, 6 and 7 of 9: every model call goes through here.
"""
import json  # decodes the lines of a streamed reply
from typing import Callable, Iterator  # types of the injected HTTP functions

import httpx  # real HTTP library, used only by the default post function

from ramayana_rag.llm.errors import LLMUnavailableError  # raised when Ollama cannot be reached
from ramayana_rag.llm.model_lock import MODEL_LOCK  # shared lock held for every call

MAX_REPLY_TOKENS = 4000  # reasoning and answer together; stops a model that keeps reasoning without answering

HttpPost = Callable[[str, dict], dict]  # takes a url and a JSON payload, returns the decoded JSON reply
HttpStream = Callable[[str, dict], Iterator[dict]]  # the same, but returns the reply piece by piece


def httpx_post(url: str, payload: dict) -> dict:  # production transport, wired in bootstrap
    """POST the payload as JSON and return the decoded reply."""
    response = httpx.post(url, json=payload, timeout=240.0)  # four minutes: a reasoning model may need one or two, longer waits mean Ollama has stalled
    response.raise_for_status()  # turn HTTP error codes into exceptions
    return response.json()  # decode the JSON body


def httpx_stream(url: str, payload: dict) -> Iterator[dict]:  # production transport for replies shown while they are written
    """POST the payload and yield each decoded line of the reply as it arrives."""
    with httpx.stream("POST", url, json=payload, timeout=240.0) as response:  # the first line may take as long as reading the prompt
        response.raise_for_status()  # turn HTTP error codes into exceptions
        for line in response.iter_lines():  # one JSON object per line
            if line.strip():  # skip keep-alive blanks
                yield json.loads(line)  # decoded piece


class OllamaChatModel:  # implements the ChatModel protocol
    """Sends chat requests to Ollama, one at a time."""

    def __init__(self, http_post: HttpPost, generator_model: str, judge_model: str, base_url: str = "http://localhost:11434",  # injected transport and server address
                 context_tokens: int = 16384, generator_think: str = "off", http_stream: HttpStream = httpx_stream, options: dict | None = None):  # context window, reasoning effort, transport for streamed replies and other model options
        self._post = http_post  # transport, replaceable in tests
        self._post_stream = http_stream  # transport that returns pieces
        self._models = {"generator": generator_model, "judge": judge_model}  # role to model name
        self._url = base_url.rstrip("/") + "/api/chat"  # Ollama chat endpoint
        self._think = {"off": False, "on": True}.get(generator_think, generator_think)  # some models take on or off, others an effort level
        self._options = options or {}  # replace the usual ones below
        self._context = context_tokens  # tokens the server must hold; Ollama silently cuts anything longer

    def _check_fits(self, messages: list[dict]) -> None:  # refuse prompts that would be cut
        """Raise when the messages are estimated to exceed the context window, instead of letting Ollama cut them."""
        characters = sum(len(message.get("content", "")) for message in messages)  # total text size
        estimate = characters // 3  # conservative estimate: about three characters per token
        if estimate > self._context - MAX_REPLY_TOKENS:  # keep room for the reply
            raise ValueError(f"prompt is about {estimate} tokens, over the {self._context}-token context; it would be cut")  # refuse instead of truncating

    def _payload(self, role: str, messages: list[dict], json_mode: bool, stream: bool) -> dict:  # one request
        """Return the checked request for one call."""
        if role not in self._models:  # reject typos before touching the network
            raise ValueError(f"unknown model role: {role}")  # tell the caller which role was bad
        self._check_fits(messages)  # fail loudly rather than send a prompt the server would cut
        payload = {"model": self._models[role], "messages": messages, "stream": stream, "keep_alive": -1,  # whole reply or pieces, model kept loaded between calls
                   "think": self._think if role == "generator" and not json_mode else False,  # reason only when writing an answer; short structured replies stay fast
                   "options": {"num_ctx": self._context, "temperature": 0, "num_predict": MAX_REPLY_TOKENS, **self._options}}  # ask for the full context window and repeatable replies
        if json_mode:  # caller wants structured output
            payload["format"] = "json"  # ask Ollama to constrain the reply to JSON
        return payload  # ready to send

    def _unavailable(self, error: Exception) -> LLMUnavailableError:  # one wording for every transport failure
        """Return the error shown when the server cannot be reached."""
        return LLMUnavailableError(f"Ollama is not reachable at {self._url}: {error}")  # friendly message

    def chat(self, role: str, messages: list[dict], json_mode: bool) -> str:  # one model call
        """Return the reply of the model that serves the role."""
        payload = self._payload(role, messages, json_mode, stream=False)  # the request
        with MODEL_LOCK:  # hold the lock for the whole call so models never overlap
            try:  # the transport may fail while Ollama is down
                reply = self._post(self._url, payload)  # send the request
            except (ConnectionError, TimeoutError, httpx.TransportError) as error:  # server unreachable or too slow
                raise self._unavailable(error) from error  # friendly message
        return reply["message"]["content"]  # the text of the model reply

    def stream(self, role: str, messages: list[dict]) -> Iterator[str]:  # one model call, piece by piece
        """Yield the plain-text reply of the model that serves the role while it is being written."""
        payload = self._payload(role, messages, json_mode=False, stream=True)  # the request
        with MODEL_LOCK:  # held until the reply is complete; read it on one thread
            try:  # the transport may fail at any piece
                for piece in self._post_stream(self._url, payload):  # each piece as it arrives
                    yield piece.get("message", {}).get("content", "")  # its text
            except (ConnectionError, TimeoutError, httpx.TransportError) as error:  # server unreachable or too slow
                raise self._unavailable(error) from error  # friendly message
