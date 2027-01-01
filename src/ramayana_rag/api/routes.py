"""HTTP endpoints; each function only translates between HTTP and the injected collaborators.

In the engine: receives the question, handles one at a time and sends the answer back.
"""
import base64  # recordings arrive as text
import logging  # records failures the user only sees as a short message
import re  # recognises a range of paragraphs
import threading  # a clock for questions that take too long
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
from ramayana_rag.llm.stopping import present  # stops a question from inside
from ramayana_rag.resilience.line import WaitingLine  # one question after the other
from ramayana_rag.voice.listener import CannotListen  # says why a recording was not understood

PASSAGE_RANGE = re.compile(r"^(.+ \d+):(\d+)-(\d+)$")  # an id such as 'Yuddha 9:9-10'
MAX_RANGE = 50  # paragraphs returned for one range
FAILED = "Something went wrong while answering. Please try again."  # shown for any other failure
FULL = "Many people are asking at the moment. Please try again in a few minutes."  # shown when the line is full
TOO_LONG = "This question took too long, so it was stopped to let others ask. Please try again, perhaps with a simpler question or as a list of facts."  # shown when the time is over
LONGEST_LINE = 8  # questions in the app at the same time; the last one waits about as many minutes
LONGEST_ANSWER = 600.0  # seconds for one question, without the time in the line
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


def build_router(agent, status_source: Callable[[], dict], passage_lookup: Callable[[str], str | None], hear: Callable[[bytes], str] | None = None, choose: Callable[[str], tuple[bool, str]] | None = None, line: WaitingLine | None = None, longest_answer: float = LONGEST_ANSWER) -> APIRouter:  # builds the routes
    """Return a router whose endpoints use the given collaborators."""
    router = APIRouter()  # collects the endpoints
    line = WaitingLine(LONGEST_LINE) if line is None else line  # an empty line counts as false; questions that are being answered or waiting

    @router.get("/api/status", response_model=StatusResponse)  # readiness check
    def status() -> StatusResponse:  # reports the flags
        """Return the readiness flags from the status source."""
        return StatusResponse(**status_source(), busy=bool(len(line)), in_line=len(line))  # plain flags, never a traceback

    @router.post("/api/ask")  # the question endpoint
    def ask(request: AskRequest) -> StreamingResponse:  # streams the answer
        """Stream progress, the growing answer and the final answer as Server-Sent Events."""

        def events() -> Iterator[str]:  # produces the frames
            """Wait in the line, hold the model lock while the agent works and yield one frame per event."""
            place = line.join()  # the note writer gives way from now on
            if place is None:  # too many
                LOGGER.warning("the waiting line is full")  # a sign for the owner
                yield format_event("error", {"text": FULL})  # at once, instead of a long wait
                return  # nothing was begun
            try:  # the place has to be given back in every case
                yield from wait_for_turn(place)  # says how many are ahead
                if not (present() and present().left):  # still somebody there
                    yield from work()  # our turn
            finally:  # answered, failed or abandoned
                line.leave(place)  # the next one may go

        def wait_for_turn(place) -> Iterator[str]:  # nothing when nobody is ahead
            """Yield a frame whenever the number of questions ahead changes, until there is none or the reader leaves."""
            told = 0  # nobody ahead, as far as the reader knows
            while (ahead := line.ahead(place, 0.5 if told else 0)) and not (present() and present().left):  # at once, then at least twice a second
                if ahead != told:  # it has moved
                    told = ahead  # said once
                    yield format_event("status", {"text": f"Waiting for {ahead} other question{'s' if ahead > 1 else ''}"})  # how long it may take

        def work() -> Iterator[str]:  # our turn has come
            """Answer the question and yield one frame per event."""
            signal = present()  # none in some tests
            clock = threading.Timer(longest_answer, signal.expire) if signal else None  # one question must not block all others
            if clock:  # there is one
                clock.daemon = True  # it must not keep the engine alive
                clock.start()  # from now on
            with MODEL_LOCK:  # only one question uses the models at a time
                try:  # the reply has already started, so a failure must be sent as an event
                    for name, payload in agent.stream(request.question, request.kanda, request.conversation, request.quick, request.picture, request.thoughtful, request.language):  # progress then result
                        data = asdict(payload) if name == "final" else {"text": payload}  # answer record or status text
                        yield format_event(name, data)  # one frame
                except Stopped:  # the reader has left, or the time is over
                    if signal and signal.expired:  # somebody still waits
                        question_log.problem(TOO_LONG)  # in the report
                        yield format_event("error", {"text": TOO_LONG})  # why
                except LLMUnavailableError as error:  # the model cannot be used
                    question_log.problem(f"{error.advice} ({error})")  # in the report
                    yield format_event("error", {"text": error.advice})  # say what to do
                except Exception as error:  # anything else must not leave the page waiting
                    question_log.problem(f"The program failed: {type(error).__name__}: {error}. Details follow in the terminal.")  # in the report
                    LOGGER.exception("answering failed")  # full details stay in the server log
                    yield format_event("error", {"text": FAILED})  # short message for the page
                finally:  # answered, failed or abandoned
                    if clock:  # still running
                        clock.cancel()  # not needed any more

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
