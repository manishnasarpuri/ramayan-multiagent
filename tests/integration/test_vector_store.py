"""Tests for ChromaVectorStore using hand-made vectors, no model."""
from ramayana_rag.domain.models import Chunk  # records the store keeps
from ramayana_rag.indexing.vector_store import ChromaVectorStore  # class under test


def make_chunk(chunk_id, kanda):  # builds a chunk with placeholder text
    """Return a chunk with the given id and kanda."""
    return Chunk(chunk_id=chunk_id, kanda=kanda, sarga=2, para_start=3, para_end=4, text=f"text {chunk_id}")  # fixed location


def test_vector_store_returns_nearest(tmp_path):  # the closest vector must come back first
    store = ChromaVectorStore(tmp_path / "chroma")  # store in a temp folder
    store.add(  # three chunks on three axes
        [make_chunk("x", "Bala"), make_chunk("y", "Ayodhya"), make_chunk("z", "Bala")],  # ids and kandas
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],  # orthogonal unit vectors
    )  # end of add
    hits = store.search([0.9, 0.1, 0.0], k=2, kanda=None)  # query near the x axis
    assert hits[0].chunk_id == "x"  # nearest chunk first
    assert hits[0].para_start == 3 and hits[0].para_end == 4  # location fields are restored


def test_vector_store_kanda_filter(tmp_path):  # the filter must exclude other kandas
    store = ChromaVectorStore(tmp_path / "chroma")  # store in a temp folder
    store.add(  # two chunks in different kandas
        [make_chunk("x", "Bala"), make_chunk("y", "Ayodhya")],  # ids and kandas
        [[1.0, 0.0], [0.9, 0.1]],  # both close to the query
    )  # end of add
    hits = store.search([1.0, 0.0], k=2, kanda="Ayodhya")  # ask for Ayodhya only
    assert [h.chunk_id for h in hits] == ["y"]  # the Bala chunk is filtered out
