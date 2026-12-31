"""HTTP endpoints; each function only translates between HTTP and the injected collaborators.

In the engine: receives the question, handles one at a time and sends the answer back.
"""
import base64  # recordings arrive as text
import logging  # records failures the user only sees as a short message
import re  # recognises a range of paragraphs
from itertools import count, takewhile  # numbers paragraphs until the chapter ends
from dataclasses import asdict  # turns the Answer record into a dict
from typing import Callable, Iterator  # types of the injected functions

from fastapi import APIRouter, HTTPException  # router and error type
from fastapi.responses import StreamingResponse  # stream replies

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.api.schemas import AskRequest, ChapterResponse, HearRequest, HearResponse, ModelRequest, ModelResponse, PassageResponse, StatusResponse  # request and reply models
from ramayana_rag.api.streaming import format_event, on_one_thread  # SSE frame builder and single-thread runner
from ramayana_rag.llm.errors import LLMUnavailableError, Stopped  # raised when the model server cannot be reached
from ramayana_rag.llm.model_lock import MODEL_LOCK  # the lock every model call shares
from ramayana_rag.voice.listener import CannotListen  # says why a recording was not understood

PASSAGE_RANGE = re.compile(r"^(.+ \d+):(\d+)-(\d+)$")  # an id such as 'Yuddha 9:9-10'
MAX_RANGE = 50  # paragraphs returned for one range
FAILED = "Something went wrong while answering. Please try again."  # shown for any other failure
LOGGER = logging.getLogger(__name__)  # server log


def find_passage(passage_id: str, lookup: Callable[[str], str | None]) -> str | None:  # one paragraph or a range
    """Return the text of a paragraph, or of every paragraph in a range; None when any of them is unknown."""
    match = PASSAGE_RANGE.match(passage_id)  # is it a range
    if match is None:  # a single paragraph
        return lookup(passage_id)  # ask the injected source
    place, first, last = match.group(1), int(match.group(2)), int(match.group(3))  # chapter and both ends
    if not first <= last < first + MAX_RANGE:  # reversed or far too long
        return None  # treat it as unknown
    texts = [lookup(f"{place}:{number}") for number in range(first, last + 1)]  # every paragraph in it
    return None if None in texts else "\n\n".join(texts)  # all of them, or nothing


def build_router(agent, status_source: Callable[[], dict], passage_lookup: Callable[[str], str | None], hear: Callable[[bytes], str] | None = None, choose: Callable[[str], tuple[bool, str]] | None = None) -> APIRouter:  # builds the routes
    """Return a router whose endpoints use the given collaborators."""
    router = APIRouter()  # collects the endpoints
    asking: set[object] = set()  # one mark per question that is being answered or waiting

    @router.get("/api/status", response_model=StatusResponse)  # readiness check
    def status() -> StatusResponse:  # reports the flags
        """Return the readiness flags from the status source."""
        return StatusResponse(**status_source(), busy=bool(asking))  # plain flags, never a traceback

    @router.post("/api/ask")  # the question endpoint
    def ask(request: AskRequest) -> StreamingResponse:  # streams the answer
        """Stream progress, the growing answer and the final answer as Server-Sent Events."""

        def events() -> Iterator[str]:  # produces the frames
            """Hold the model lock while the agent works and yield one frame per event."""
            mark = object()  # stands for this question
            asking.add(mark)  # the note writer gives way from now on
            with MODEL_LOCK:  # only one question uses the models at a time
                try:  # the reply has already started, so a failure must be sent as an event
                    for name, payload in agent.stream(request.question, request.kanda, request.conversation, request.quick, request.picture, request.thoughtful):  # progress then result
                        data = asdict(payload) if name == "final" else {"text": payload}  # answer record or status text
                        yield format_event(name, data)  # one frame
                except Stopped:  # the reader has left
                    pass  # nobody waits for a reply
                except LLMUnavailableError as error:  # the model cannot be used
                    question_log.problem(f"{error.advice} ({error})")  # in the report
                    yield format_event("error", {"text": error.advice})  # say what to do
                except Exception as error:  # anything else must not leave the page waiting
                    question_log.problem(f"The program failed: {type(error).__name__}: {error}. Details follow in the terminal.")  # in the report
                    LOGGER.exception("answering failed")  # full details stay in the server log
                    yield format_event("error", {"text": FAILED})  # short message for the page
                finally:  # answered, failed or abandoned
                    asking.discard(mark)  # no longer waiting

        return StreamingResponse(on_one_thread(events(), format_event("wait", {})), media_type="text/event-stream")  # SSE reply

    @router.post("/api/model", response_model=ModelResponse)  # the switch on the page
    def model(request: ModelRequest) -> ModelResponse:  # takes as long as the connection test
        """Test the connection to a model and use it when the test is good; otherwise say why not."""
        done, message = choose(request.model) if choose else (False, "This engine has only one model.")  # switched, or a reason
        return ModelResponse(done=done, message=message)  # for the page

    @router.post("/api/hear", response_model=HearResponse)  # a spoken question
    def heard(request: HearRequest) -> HearResponse:  # quick, and without the language model
        """Return what was said in a recording, or 422 with the reason."""
        try:  # it may be silence, or no recording at all
            if hear is None:  # not wired
                raise CannotListen("Speaking is not available.")  # say so
            return HearResponse(text=hear(base64.b64decode(request.recording, validate=True)))  # in words
        except (CannotListen, ValueError) as error:  # ValueError: not base64
            raise HTTPException(status_code=422, detail=str(error) if isinstance(error, CannotListen) else "This is not a recording.") from error  # shown on the page

    @router.get("/api/passage/{passage_id}", response_model=PassageResponse)  # citation lookup
    def passage(passage_id: str) -> PassageResponse:  # returns one passage
        """Return the text of a passage, or 404 if the id is unknown."""
        text = find_passage(passage_id, passage_lookup)  # one paragraph or a range
        if text is None:  # no such passage
            raise HTTPException(status_code=404, detail="Unknown passage id")  # not found
        return PassageResponse(passage_id=passage_id, text=text)  # the text behind the citation

    @router.get("/api/chapter/{place}", response_model=ChapterResponse)  # reading on from a citation
    def chapter(place: str) -> ChapterResponse:  # returns one chapter
        """Return every paragraph of a chapter such as 'Bala 2', or 404 if it is unknown."""
        paragraphs = list(takewhile(lambda text: text is not None, (passage_lookup(f"{place}:{number}") for number in count(1))))  # until there is no next one
        if not paragraphs:  # no such chapter
            raise HTTPException(status_code=404, detail="Unknown chapter")  # not found
        return ChapterResponse(place=place, paragraphs=paragraphs)  # in the order of the book

    return router  # ready to include in the app
