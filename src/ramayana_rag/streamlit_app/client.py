"""Talks to the web API for the Streamlit page; shows nothing itself.

On the page: sends the question to the engine and receives its progress and the answer.
"""
import base64  # sends a recording as text
import json  # decodes event data
import re  # joins the lines of the printed page
from typing import Iterable, Iterator  # types of the event reader

import httpx  # HTTP client

from ramayana_rag.lines import whole_lines  # splits a reply
from ramayana_rag.resilience.breaker import CircuitBreaker  # leaves an engine alone that does not answer

ANSWER_TIMEOUT = 300.0  # seconds without any news before giving up on an answer
LISTEN_TIMEOUT = 240.0  # seconds; the first time, the helper program is made
SWITCH_TIMEOUT = 45.0  # seconds; longer than the engine gives its connection test
SHORT_TIMEOUT = 5.0  # seconds for everything that needs no model

ENGINE = CircuitBreaker("engine", failures=3, pause=5.0)  # every drawing asks it several times, so a hanging engine would hold up the page for many seconds
NOT_REACHABLE = "The app's engine is not reachable."  # nothing answers
TAKEN = "Another program is using port 8001, which this app needs. Stop that program and start the app again."  # somebody else answers


class NotAccepted(Exception):  # the engine is there, but it does not take the question
    """Raised with the reason, in words for the reader."""


def read_events(lines: Iterable[str]) -> Iterator[tuple[str, dict]]:  # pure, so it is easy to test
    """Yield the name and data of each Server-Sent Event."""
    name = "message"  # name used when none is given
    for line in lines:  # one line at a time
        if line.startswith("event: "):  # start of an event
            name = line[7:]  # its name
        elif line.startswith("data: "):  # its content
            yield name, json.loads(line[6:])  # one complete event


def _reason(response: httpx.Response) -> str:  # of a refused question
    """Return why the engine did not accept a question, in its own words."""
    try:  # it sends a list of reasons
        return response.json()["detail"][0]["msg"].removeprefix("Value error, ")  # the first one, without the technical beginning
    except (ValueError, KeyError, IndexError, TypeError):  # another form
        return "This question cannot be used."  # better than nothing


def _get(url: str) -> httpx.Response:  # every short question to the engine
    """Ask the engine, or fail at once while it is left alone."""
    if ENGINE.wait():  # it did not answer several times
        raise httpx.ConnectError("the engine is left alone for a moment")  # the same as no answer
    try:  # it may not be there
        response = httpx.get(url, timeout=SHORT_TIMEOUT)  # a few milliseconds
    except httpx.HTTPError:  # no answer
        ENGINE.bad()  # one more failure
        raise  # as usual
    ENGINE.good()  # it answers, whatever it says
    return response  # as it is


def _status(base_url: str) -> dict:  # used by everything that asks how the engine is
    """Return the engine's report on itself; raise ValueError when something else answers."""
    status = _get(f"{base_url}/api/status").json()  # not even JSON from many programs
    if not isinstance(status, dict):  # from another program
        raise ValueError("no report of this engine")  # not ours
    return status  # flags and counts


def stream_answer(base_url: str, question: str, kanda: str | None, conversation: str, quick: bool = False, thoughtful: bool = False, picture: str | None = None, language: str | None = None) -> Iterator[tuple[str, dict]]:  # one question
    """Ask a question and yield progress, the growing answer and the final answer."""
    body = {"question": question, "kanda": kanda, "conversation": conversation, "quick": quick, "thoughtful": thoughtful, "picture": picture, "language": language}  # the engine's request format
    with httpx.stream("POST", f"{base_url}/api/ask", json=body, timeout=ANSWER_TIMEOUT) as response:  # keep the reply open
        if response.status_code == 422:  # the question or the picture cannot be used
            response.read()  # the reason
            raise NotAccepted(_reason(response))  # for the reader
        response.raise_for_status()  # turn HTTP error codes into exceptions
        yield from read_events(whole_lines(response.iter_text()))  # events as they arrive


def hear(base_url: str, recording: bytes) -> tuple[bool, str]:  # a spoken question
    """Return whether a recording was understood, and what was said or why not."""
    try:  # the engine may not be running
        response = httpx.post(f"{base_url}/api/hear", json={"recording": base64.b64encode(recording).decode()}, timeout=LISTEN_TIMEOUT)  # as text
        reply = response.json()  # words or a reason
    except (httpx.HTTPError, ValueError):  # no answer, or none that can be read
        return False, "The app's engine is not reachable."  # say so
    reason = reply.get("detail")  # only when it failed
    return (True, reply["text"]) if response.is_success else (False, reason if isinstance(reason, str) else "This recording cannot be used.")  # one of the two


def running(base_url: str) -> bool:  # asked before the page is drawn
    """Return True when the engine answers."""
    try:  # it may still be starting
        there = httpx.get(f"{base_url}/api/status", timeout=SHORT_TIMEOUT).is_success  # any good answer will do; asked directly, because this waits for a start
        if there:  # it has started
            ENGINE.good()  # no pause is needed any more
        return there  # yes or no
    except httpx.HTTPError:  # no answer
        return False  # not yet


def fetch_passage(base_url: str, passage_id: str) -> str | None:  # text behind a citation
    """Return the passage as flowing paragraphs, or None when it is unknown."""
    try:  # the engine may have stopped
        response = _get(f"{base_url}/api/passage/{passage_id}")  # ask the API
    except httpx.HTTPError:  # no answer
        return None  # the sidebar says why
    return flowing(response.json()["text"]) if response.is_success else None  # unknown ids give an error code


def fetch_chapter(base_url: str, place: str) -> list[str]:  # reading on from a citation
    """Return the paragraphs of a chapter, or an empty list when there is no such chapter."""
    try:  # the engine may have stopped
        response = _get(f"{base_url}/api/chapter/{place}")  # ask the API
    except httpx.HTTPError:  # no answer
        return []  # the sidebar says why
    return [flowing(text) for text in response.json()["paragraphs"]] if response.is_success else []  # unknown chapters give an error code


def quick_state(base_url: str) -> tuple[bool, str]:  # can the switch be used
    """Return whether quick answers are ready, and a line that says what they are or how far their preparation is."""
    try:  # the API may not be running
        status = _status(base_url)  # counts
    except (httpx.HTTPError, ValueError):  # no usable answer
        return False, "Not available now"  # the missing engine is reported elsewhere
    if status.get("quick_ready"):  # every chapter has notes
        return True, "Reads short notes instead of the full text: faster, but can miss details"  # what to expect
    return False, f"Getting ready: {status.get('chapters_noted', 0)} of {status.get('chapters', 0)} chapters"  # how far


def model_state(base_url: str) -> tuple[str, str]:  # position of the switch
    """Return which model writes the answers, local, openai or cloudflare, and its name; two empty texts when the engine cannot say."""
    try:  # the engine may not be running
        status = _status(base_url)  # the engine knows, the page does not guess
        return status["model"], status["model_name"]  # both
    except (httpx.HTTPError, ValueError, KeyError):  # no answer, or an engine that was started before there was a switch
        return "", ""  # unknown


def choose_model(base_url: str, wanted: str) -> tuple[bool, str]:  # the reader moved the switch
    """Ask the engine to test the connection to a model and to use it; return whether it does, and a sentence for the reader."""
    try:  # the engine may have stopped
        reply = httpx.post(f"{base_url}/api/model", json={"model": wanted}, timeout=SWITCH_TIMEOUT).raise_for_status().json()  # takes a few seconds
        return reply["done"], reply["message"]  # switched, or the reason
    except (httpx.HTTPError, ValueError, KeyError):  # no usable answer
        return False, "The app's engine did not answer. The model was not changed."  # say so


def for_visitors(base_url: str) -> bool | None:  # asked before the page starts
    """Return whether the running engine was started for visitors, or None when it does not answer."""
    try:  # it may have just stopped
        return bool(_status(base_url).get("hosted", False))  # an engine of an older version is a private one
    except (httpx.HTTPError, ValueError):  # no usable answer
        return None  # unknown


def problems(base_url: str) -> list[str]:  # readiness check
    """Return a sentence for each thing that is not ready."""
    try:  # the API may not be running
        status = _status(base_url)  # both flags
    except httpx.HTTPError:  # no answer
        return [NOT_REACHABLE]  # nothing else can be known
    except ValueError:  # an answer, but not from this app
        return [TAKEN]  # say who is in the way
    if "index_ready" not in status or "ollama_ok" not in status:  # the same, in better manners
        return [TAKEN]  # as above
    found = []  # what is missing
    if not status["index_ready"]:  # never built
        found.append("The search index has not been built.")  # say so
    if not status["ollama_ok"] and status.get("model", "local") == "local":  # model server down, and needed
        found.append("The model server is not reachable. Start Ollama.")  # say so
    return found  # empty when all is well


def flowing(text: str) -> str:  # the book was scanned line by line
    """Join printed lines and split words inside each paragraph; blank lines still separate paragraphs."""
    joined = (re.sub(r"-\s*\n\s*(?=[a-z])", "", part) for part in re.split(r"\n\s*\n", text))  # whole words
    return "\n\n".join(" ".join(part.split()) for part in joined)  # one line per paragraph
