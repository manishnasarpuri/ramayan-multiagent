"""The board on which the agents leave their results for each other.

Every agent reads what it needs from the board and writes only its own part.
"""
from dataclasses import dataclass, field  # record with fresh lists

from ramayana_rag.domain.models import Hit  # a paragraph with its place


@dataclass  # changed by the agents while they work
class Board:  # one for each question
    """Everything known about the present question."""

    question: str  # in full words
    kanda: str | None = None  # only this book, or all
    quick: bool = False  # facts instead of the book
    thoughtful: bool = False  # an explanation instead of points
    parts: list[str] = field(default_factory=list)  # searches made beside the question itself
    sides: list[str] = field(default_factory=list)  # sides of the question that the answer has to cover
    evidence: list[Hit] = field(default_factory=list)  # what the writer reads
    book: list[Hit] | None = None  # paragraphs behind the facts, for a quick answer
    feelings: list[tuple[int, list[str]]] = field(default_factory=list)  # numbers of moving paragraphs, and what is felt in them
    teachings: list[int] = field(default_factory=list)  # numbers of paragraphs in which the book itself teaches something
    rounds: int = 0  # how often the research agent searched
    draft: str = ""  # what the writer wrote
    text: str = ""  # what the checker let through
    missing: str | None = None  # what was left out, and why
    trace: list[str] = field(default_factory=list)  # short notes for "How I answered"

    @property  # derived
    def checks(self) -> list[Hit]:  # text that sources and quotations are compared with
        """Return the paragraphs of the book behind the evidence."""
        return self.evidence if self.book is None else self.book  # facts are not the book
