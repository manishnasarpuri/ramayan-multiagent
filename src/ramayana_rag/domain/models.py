"""Plain data used across the package; imports nothing from the project.

The records that every part passes to the next.
"""
from dataclasses import dataclass, field  # frozen records and default factories


@dataclass(frozen=True)  # immutable so instances are safe to share
class Passage:  # declares this type
    """One paragraph of the source text with its location."""

    kanda: str  # book name, for example "Ayodhya"
    sarga: int  # chapter number inside the book
    para: int  # paragraph number inside the chapter
    text: str  # the paragraph text
    title: str = ""  # translator's title of the chapter, empty when it has none

    @property  # read-only derived value
    def passage_id(self) -> str:  # citation-style id of this paragraph
        """Return the id in the form 'Ayodhya 12:4'."""
        return f"{self.kanda} {self.sarga}:{self.para}"  # kanda, sarga and paragraph

    @property  # read-only derived value
    def sarga_id(self) -> str:  # id of the chapter holding this paragraph
        """Return the id in the form 'Ayodhya 12'."""
        return f"{self.kanda} {self.sarga}"  # kanda and sarga only


def titled(item) -> str:  # one format for indexing and reranking
    """Return the text of a chunk or hit headed by its book, chapter and title; the plain text when it has no title."""
    if not item.title:  # nothing to add
        return item.text  # unchanged
    return f"{item.kanda} Kanda, chapter {item.sarga}: {item.title}. {' '.join(item.text.split())}"  # heading then the text on one line


@dataclass(frozen=True)  # immutable record
class Chunk:  # declares this type
    """A span of consecutive paragraphs that is indexed as one unit."""

    chunk_id: str  # unique key of the chunk
    kanda: str  # book name
    sarga: int  # chapter number
    para_start: int  # first paragraph covered
    para_end: int  # last paragraph covered
    text: str  # the chunk text
    title: str = ""  # title of its chapter, empty when it has none

    @property  # read-only derived value
    def search_text(self) -> str:  # what the indexes see
        """Return the text headed by its book, chapter and chapter title."""
        return titled(self)  # shared with search results


@dataclass(frozen=True)  # immutable record
class Hit:  # declares this type
    """A search result: a chunk with its location and score."""

    chunk_id: str  # key of the matching chunk
    kanda: str  # book name
    sarga: int  # chapter number
    para_start: int  # first paragraph covered, needed to check citations
    para_end: int  # last paragraph covered, needed to check citations
    text: str  # the chunk text
    score: float  # relevance score from the retriever
    title: str = ""  # title of its chapter, empty when it has none
    cites: tuple[int, ...] = ()  # paragraphs a note stands for; empty for text of the book, which stands for itself

    @property  # read-only derived value
    def search_text(self) -> str:  # what the reranker sees
        """Return the text headed by its book, chapter and chapter title."""
        return titled(self)  # shared with indexed chunks


@dataclass(frozen=True)  # immutable record
class Answer:  # declares this type
    """The final reply returned to the user."""

    text: str  # the answer text with citation tags
    citations: list[str]  # citation ids used in the answer
    rounds: int  # retrieval rounds that were run
    subqueries: list[str]  # sub-queries the planner produced
    missing: str | None = None  # part of the question the text does not cover
    trace: list[str] = field(default_factory=list)  # step-by-step log of the run
    seen: str = ""  # what a picture shows, when one was sent
    english: str = ""  # the checked English text, when the answer was translated
    language: str = "en"  # language of the text
