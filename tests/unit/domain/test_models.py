"""Tests for the domain models and protocols."""
from ramayana_rag.domain.models import Answer, Passage  # data classes under test
from ramayana_rag.domain.protocols import Embedder  # protocol under test


class FakeEmbedder:  # a minimal class that matches the Embedder protocol
    """Stand-in embedder used to check protocol conformance."""

    def embed(self, texts):  # the one method the protocol requires
        """Return one fixed vector per text."""
        return [[0.0] for _ in texts]  # a constant vector for each input

    def embed_query(self, query):  # question side of the protocol
        """Return the vector of one text."""
        return self.embed([query])[0]  # same as a passage here


def test_passage_id_format():  # passage_id is "Kanda sarga:para"
    p = Passage(kanda="Ayodhya", sarga=12, para=4, text="x")  # build a passage
    assert p.passage_id == "Ayodhya 12:4"  # check the citation form


def test_sarga_id_format():  # sarga_id is "Kanda sarga"
    p = Passage(kanda="Ayodhya", sarga=12, para=4, text="x")  # build a passage
    assert p.sarga_id == "Ayodhya 12"  # check the sarga key


def test_answer_defaults_to_no_missing_part():  # missing defaults to None
    a = Answer(text="t", citations=[], rounds=1, subqueries=[])  # build with defaults
    assert a.missing is None  # nothing is missing by default
    assert a.trace == []  # trace starts empty


def test_protocols_are_runtime_checkable():  # isinstance works on protocols
    assert isinstance(FakeEmbedder(), Embedder)  # the fake satisfies Embedder
