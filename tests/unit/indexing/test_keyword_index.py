"""Tests for BM25KeywordIndex."""
from ramayana_rag.domain.models import Chunk  # records the index stores
from ramayana_rag.indexing.keyword_index import BM25KeywordIndex  # class under test


def make_chunk(chunk_id, kanda, text):  # builds a small chunk for the tests
    """Return a one-paragraph chunk with the given id, kanda and text."""
    return Chunk(chunk_id=chunk_id, kanda=kanda, sarga=1, para_start=1, para_end=1, text=text)  # fixed location, varying text


def sample_index(tmp_path):  # builds an index over three chunks
    """Return an index holding chunks from two kandas."""
    index = BM25KeywordIndex(tmp_path / "bm25.pkl")  # index backed by a temp file
    index.add([  # three chunks, two kandas
        make_chunk("a", "Bala", "Rama and Lakshmana followed the sage Visvamitra"),  # mentions Rama in Bala
        make_chunk("b", "Ayodhya", "Bharata wept for Dasaratha in the palace"),  # no Rama
        make_chunk("c", "Ayodhya", "Rama went into exile in the forest"),  # mentions Rama in Ayodhya
    ])  # end of the add call
    return index  # ready for searching


def test_keyword_index_finds_exact_name(tmp_path):  # a rare name should rank its chunk first
    index = sample_index(tmp_path)  # three chunks indexed
    hits = index.search("Bharata", k=3, kanda=None)  # search for a name in one chunk only
    assert hits[0].chunk_id == "b"  # the chunk holding the name ranks first


def test_keyword_index_kanda_filter(tmp_path):  # the kanda filter must exclude other books
    index = sample_index(tmp_path)  # three chunks indexed
    hits = index.search("Rama", k=3, kanda="Ayodhya")  # restrict to one book
    assert [h.chunk_id for h in hits] == ["c"]  # only the Ayodhya chunk with the name remains


def test_keyword_index_reload(tmp_path):  # saved index must work after reload
    sample_index(tmp_path)  # build and save
    reloaded = BM25KeywordIndex(tmp_path / "bm25.pkl")  # load from disk
    assert reloaded.search("Bharata", k=1, kanda=None)[0].chunk_id == "b"  # same answer as before
