"""Small interfaces the rest of the package depends on.

All stages: what each part expects from the others.
"""
from typing import Iterator, Protocol, runtime_checkable  # structural typing support

from ramayana_rag.domain.models import Chunk, Hit, Passage  # data the interfaces exchange


@runtime_checkable  # allows isinstance checks in tests
class Chunker(Protocol):  # declares this type
    """Turns passages into chunks."""

    def split(self, passages: list[Passage]) -> list[Chunk]:  # one job: chunking
        """Return chunks built from the passages."""
        ...  # implemented by concrete classes


@runtime_checkable  # allows isinstance checks in tests
class Embedder(Protocol):  # declares this type
    """Turns texts into vectors."""

    def embed(self, texts: list[str]) -> list[list[float]]:  # one vector per text
        """Return one vector for each text."""
        ...  # implemented by concrete classes

    def embed_query(self, query: str) -> list[float]:  # questions may need an instruction
        """Return the vector of a question."""
        ...  # implemented by concrete classes


@runtime_checkable  # allows isinstance checks in tests
class VectorStore(Protocol):  # declares this type
    """Stores chunk vectors and searches them."""

    def add(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:  # write side
        """Store the chunks with their vectors."""
        ...  # implemented by concrete classes

    def search(self, vector: list[float], k: int, kanda: str | None) -> list[Hit]:  # read side
        """Return the k nearest chunks, optionally within one kanda."""
        ...  # implemented by concrete classes


@runtime_checkable  # allows isinstance checks in tests
class KeywordIndex(Protocol):  # declares this type
    """Stores chunk text and searches it by keywords."""

    def add(self, chunks: list[Chunk]) -> None:  # write side
        """Index the chunks."""
        ...  # implemented by concrete classes

    def search(self, query: str, k: int, kanda: str | None) -> list[Hit]:  # read side
        """Return the k best keyword matches, optionally within one kanda."""
        ...  # implemented by concrete classes


@runtime_checkable  # allows isinstance checks in tests
class ParentStore(Protocol):  # declares this type
    """Holds the full text of each sarga."""

    def put(self, sarga_id: str, text: str) -> None:  # write side
        """Save the sarga text under its id."""
        ...  # implemented by concrete classes

    def get(self, sarga_id: str) -> str | None:  # read side
        """Return the sarga text, or None if unknown."""
        ...  # implemented by concrete classes


@runtime_checkable  # allows isinstance checks in tests
class Reranker(Protocol):  # declares this type
    """Scores texts against a query."""

    def score(self, query: str, texts: list[str]) -> list[float]:  # one score per text
        """Return a relevance score for each text."""
        ...  # implemented by concrete classes


@runtime_checkable  # allows isinstance checks in tests
class ChatModel(Protocol):  # declares this type
    """Sends chat messages to a language model."""

    def chat(self, role: str, messages: list[dict], json_mode: bool) -> str:  # one model call
        """Return the model reply for the given role and messages."""
        ...  # implemented by concrete classes

    def stream(self, role: str, messages: list[dict]) -> Iterator[str]:  # one model call, piece by piece
        """Yield the plain-text reply while it is being written."""
        ...  # implemented by concrete classes
