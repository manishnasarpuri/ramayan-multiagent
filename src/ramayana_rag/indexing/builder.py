"""Writes chunks and sarga text into the three stores.

Not a stage of answering: used only when the index is built, last step.
"""
from dataclasses import dataclass  # simple immutable report record

from ramayana_rag.domain.models import Chunk, Passage  # data the builder consumes
from ramayana_rag.domain.protocols import Embedder, KeywordIndex, ParentStore, VectorStore  # interfaces only, no concrete classes


@dataclass(frozen=True)  # immutable so a report cannot be altered after the build
class BuildReport:  # counts describing what a build wrote
    """How many passages, chunks and sargas were indexed."""

    passages: int  # paragraphs received
    chunks: int  # chunks written to the vector store and keyword index
    sargas: int  # sargas written to the parent store


class IndexBuilder:  # one job: fill all stores from chunks and passages
    """Embeds chunks, writes them to both indexes, and stores full sarga text."""

    def __init__(self, vector_store: VectorStore, keyword_index: KeywordIndex, parent_store: ParentStore, embedder: Embedder):  # every dependency is injected
        self._vector_store = vector_store  # target for chunk vectors
        self._keyword_index = keyword_index  # target for keyword search data
        self._parent_store = parent_store  # target for full sarga text
        self._embedder = embedder  # turns chunk text into vectors

    def build(self, chunks: list[Chunk], passages: list[Passage]) -> BuildReport:  # the single public operation
        """Write every store and return the counts."""
        vectors = self._embedder.embed([chunk.search_text for chunk in chunks])  # one vector per chunk, in chunk order
        self._vector_store.add(chunks, vectors)  # semantic index
        self._keyword_index.add(chunks)  # keyword index
        sargas: dict[str, list[str]] = {}  # paragraph texts grouped by sarga id, kept in reading order
        for passage in passages:  # walk paragraphs in the order given
            sargas.setdefault(passage.sarga_id, []).append(passage.text)  # group under the sarga id
        for sarga_id, texts in sargas.items():  # one parent record per sarga
            self._parent_store.put(sarga_id, "\n\n".join(texts))  # blank line between paragraphs keeps them distinct
        return BuildReport(passages=len(passages), chunks=len(chunks), sargas=len(sargas))  # summary of the work
