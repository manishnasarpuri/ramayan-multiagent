"""Tests for IndexBuilder using fake stores."""
from ramayana_rag.domain.models import Chunk, Passage  # data the builder receives
from ramayana_rag.indexing.builder import BuildReport, IndexBuilder  # unit under test


class FakeEmbedder:  # implements Embedder and records what it embedded
    """Returns a one-number vector per text."""

    def __init__(self):  # start with no recorded calls
        self.seen: list[str] = []  # texts embedded so far

    def embed(self, texts: list[str]) -> list[list[float]]:  # Embedder protocol method
        """Record the texts and return their lengths as vectors."""
        self.seen.extend(texts)  # remember what was embedded
        return [[float(len(t))] for t in texts]  # deterministic vector per text

    def embed_query(self, query):  # question side of the protocol
        """Return the vector of one text."""
        return self.embed([query])[0]  # same as a passage here


class FakeVectorStore:  # implements VectorStore write side
    """Records added chunks and vectors."""

    def __init__(self):  # start empty
        self.chunks: list[Chunk] = []  # chunks received
        self.vectors: list[list[float]] = []  # vectors received

    def add(self, chunks, vectors) -> None:  # VectorStore.add
        """Store the arguments for later assertions."""
        self.chunks.extend(chunks)  # keep the chunks
        self.vectors.extend(vectors)  # keep the vectors

    def search(self, vector, k, kanda):  # VectorStore.search, unused here
        """Return nothing."""
        return []  # the builder never searches


class FakeKeywordIndex:  # implements KeywordIndex write side
    """Records added chunks."""

    def __init__(self):  # start empty
        self.chunks: list[Chunk] = []  # chunks received

    def add(self, chunks) -> None:  # KeywordIndex.add
        """Store the chunks."""
        self.chunks.extend(chunks)  # keep them

    def search(self, query, k, kanda):  # KeywordIndex.search, unused here
        """Return nothing."""
        return []  # the builder never searches


class FakeParentStore:  # implements ParentStore
    """Keeps sarga text in a dict."""

    def __init__(self):  # start empty
        self.data: dict[str, str] = {}  # sarga id to text

    def put(self, sarga_id: str, text: str) -> None:  # ParentStore.put
        """Save the text."""
        self.data[sarga_id] = text  # store under the id

    def get(self, sarga_id: str):  # ParentStore.get
        """Return the text or None."""
        return self.data.get(sarga_id)  # lookup


PASSAGES = [  # two sargas, three paragraphs in the first
    Passage("Bala", 1, 1, "First para."),  # first paragraph of Bala 1
    Passage("Bala", 1, 2, "Second para."),  # second paragraph of Bala 1
    Passage("Bala", 1, 3, "Third para."),  # third paragraph of Bala 1
    Passage("Ayodhya", 2, 1, "Other sarga."),  # a paragraph of a different sarga
]
CHUNKS = [  # one chunk per sarga
    Chunk("Bala 1:1-3", "Bala", 1, 1, 3, "First para.\nSecond para.\nThird para."),  # covers all of Bala 1
    Chunk("Ayodhya 2:1-1", "Ayodhya", 2, 1, 1, "Other sarga."),  # covers Ayodhya 2
]


def make():  # builds a builder with fresh fakes
    """Return the builder and its fakes."""
    vs, ki, ps, em = FakeVectorStore(), FakeKeywordIndex(), FakeParentStore(), FakeEmbedder()  # fresh fakes
    return IndexBuilder(vs, ki, ps, em), vs, ki, ps, em  # wired by parameters only


def test_builder_writes_every_store():  # each store gets data
    """Vector, keyword and parent stores all receive the data."""
    builder, vs, ki, ps, em = make()  # fresh setup
    report = builder.build(CHUNKS, PASSAGES)  # run the build
    assert vs.chunks == CHUNKS  # vector store got the chunks
    assert len(vs.vectors) == 2  # one vector per chunk
    assert em.seen == [c.text for c in CHUNKS]  # embedder saw chunk texts
    assert ki.chunks == CHUNKS  # keyword index got the chunks
    assert set(ps.data) == {"Bala 1", "Ayodhya 2"}  # parent store has both sargas
    assert report == BuildReport(passages=4, chunks=2, sargas=2)  # counts match


def test_parent_store_has_full_sarga():  # parent text holds every paragraph
    """The stored sarga text contains every paragraph of that sarga."""
    builder, _, _, ps, _ = make()  # fresh setup
    builder.build(CHUNKS, PASSAGES)  # run the build
    stored = ps.get("Bala 1")  # fetch the sarga
    for text in ("First para.", "Second para.", "Third para."):  # every paragraph
        assert text in stored  # must be present
    assert "Other sarga." not in stored  # no leakage from other sargas
