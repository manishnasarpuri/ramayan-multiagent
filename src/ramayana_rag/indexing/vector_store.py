"""Chroma-backed vector store, collection 'ramayana'.

Search: keeps the sections and their numbers. Filled when the index is built.
"""
from pathlib import Path  # type of the folder location

import chromadb  # persistent vector database
import numpy as np  # all vectors in one table

from ramayana_rag.domain.models import Chunk, Hit  # records stored and returned


MAX_WRITE_BATCH = 5000  # below chroma's limit of 5461 items per write


class ChromaVectorStore:  # implements the VectorStore protocol
    """Stores chunk vectors on disk and finds the nearest ones."""

    def __init__(self, path: Path) -> None:  # the folder location is injected
        Path(path).mkdir(parents=True, exist_ok=True)  # chroma needs the folder to exist
        client = chromadb.PersistentClient(path=str(path))  # on-disk database
        self._collection = client.get_or_create_collection("ramayana", metadata={"hnsw:space": "cosine"})  # cosine distance suits normalised embeddings

    def add(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:  # write side of the protocol
        """Store the chunks with their vectors."""
        if not chunks:  # chroma rejects empty batches
            return  # nothing to store
        metadatas = [  # location fields kept beside each vector
            {"kanda": c.kanda, "sarga": c.sarga, "para_start": c.para_start, "para_end": c.para_end, "title": c.title}  # all needed to rebuild a Hit
            for c in chunks  # one record per chunk
        ]  # end of the list
        for start in range(0, len(chunks), MAX_WRITE_BATCH):  # chroma caps how many items one write may carry
            end = start + MAX_WRITE_BATCH  # last position of this batch
            self._collection.upsert(ids=[c.chunk_id for c in chunks[start:end]], embeddings=vectors[start:end], documents=[c.text for c in chunks[start:end]], metadatas=metadatas[start:end])  # upsert so rebuilds do not duplicate

    def search(self, vector: list[float], k: int, kanda: str | None) -> list[Hit]:  # read side of the protocol
        """Return the k nearest chunks, optionally within one kanda."""
        where = {"kanda": kanda} if kanda is not None else None  # metadata filter for one book
        result = self._collection.query(query_embeddings=[vector], n_results=k, where=where)  # nearest-neighbour search
        hits: list[Hit] = []  # results converted to Hit records
        for chunk_id, text, meta, distance in zip(result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]):  # one row per match
            hits.append(Hit(chunk_id, meta["kanda"], meta["sarga"], meta["para_start"], meta["para_end"], text, 1.0 - float(distance), meta.get("title") or ""))  # cosine similarity is one minus distance
        return hits  # nearest first

    def everything(self) -> tuple[list[Hit], np.ndarray]:  # for the hierarchical search, which compares inside chosen chapters
        """Return every chunk and its vector, in the same order."""
        saved = self._collection.get(include=["documents", "metadatas", "embeddings"])  # all at once, a few thousand
        hits = [Hit(chunk_id, meta["kanda"], meta["sarga"], meta["para_start"], meta["para_end"], text, 0.0, meta.get("title") or "") for chunk_id, text, meta in zip(saved["ids"], saved["documents"], saved["metadatas"])]  # as search results without a score
        return hits, np.array(saved["embeddings"], dtype="float32")  # rows match the list
