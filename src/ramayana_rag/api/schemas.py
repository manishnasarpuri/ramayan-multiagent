"""Request and response models of the HTTP API.

In the engine: checks the shape of the question and of the replies.
"""
from typing import Literal  # only these models

from pydantic import BaseModel, Field, model_validator  # base class and checks

from ramayana_rag.config.settings import LONGEST_QUESTION  # what the model can still read
from ramayana_rag.languages.known import LANGUAGES  # those the app speaks
from ramayana_rag.agents.picture import LARGEST_PICTURE, PictureAgent  # what a picture may be


class AskRequest(BaseModel):  # body of POST /api/ask
    """A question, optionally limited to one kanda."""

    question: str = ""  # the user's question text; may be empty when there is a picture
    kanda: str | None = None  # optional book filter
    quick: bool = False  # answer from the chapter notes instead of the book
    thoughtful: bool = False  # explain instead of listing points
    picture: str | None = Field(default=None, max_length=LARGEST_PICTURE)  # a JPEG or PNG picture in base64
    language: str | None = None  # short name of the language of the answer; None means that of the question
    conversation: str | None = Field(default=None, max_length=64)  # which conversation this belongs to, so follow-ups can be understood

    @model_validator(mode="after")  # when all fields are known
    def something_to_answer(self) -> "AskRequest":  # rejects empty input
        """Raise if there is neither a question nor a usable picture."""
        if self.picture is not None and not PictureAgent.usable(self.picture):  # something else was sent
            raise ValueError("The picture must be a JPEG or PNG file.")  # becomes a 422 reply
        if self.language is not None and self.language not in LANGUAGES:  # one the app does not speak
            raise ValueError("This language is not available.")  # becomes a 422 reply
        if len(self.question) > LONGEST_QUESTION:  # such as a pasted page
            raise ValueError(f"The question is too long. Please use at most {LONGEST_QUESTION:,} letters.")  # reported to the client as 422
        if not self.question.strip() and self.picture is None:  # nothing but whitespace
            raise ValueError("The question must not be blank.")  # becomes a 422 reply
        return self  # accepted unchanged


class HearRequest(BaseModel):  # body of POST /api/hear
    """A spoken question."""

    recording: str = Field(max_length=LARGEST_PICTURE)  # a WAV file in base64


class HearResponse(BaseModel):  # reply of POST /api/hear
    """What was understood."""

    text: str  # to be shown before it is asked


class StatusResponse(BaseModel):  # body of GET /api/status
    """Readiness flags shown by the page."""

    index_ready: bool  # whether the search index exists
    ollama_ok: bool  # whether the model server answers
    busy: bool = False  # whether a question is being answered or waiting
    in_line: int = 0  # how many questions are in the app
    chapters_noted: int = 0  # chapters that have notes
    chapters: int = 0  # chapters of the book
    quick_ready: bool = False  # whether nearly every chapter has notes; one in a hundred may be missing
    model: str = "local"  # who writes the answers: local, openai or cloudflare
    model_name: str = ""  # its full name
    hosted: bool = False  # whether the engine was started for visitors: no question log, no OpenAI


class ModelRequest(BaseModel):  # body of POST /api/model
    """The model the reader wants."""

    model: Literal["local", "openai", "cloudflare"]  # nothing else exists


class ModelResponse(BaseModel):  # reply of POST /api/model
    """Whether the switch moved."""

    done: bool  # only after a good connection test
    message: str  # what happened, or what to do


class PassageResponse(BaseModel):  # body of GET /api/passage/{id}
    """The text behind one citation."""

    passage_id: str  # the id that was asked for
    text: str  # the stored text


class ChapterResponse(BaseModel):  # body of GET /api/chapter/{place}
    """A whole chapter."""

    place: str  # book and chapter number
    paragraphs: list[str]  # numbered from 1, as in the citations
