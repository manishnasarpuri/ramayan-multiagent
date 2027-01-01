"""Wiring test: bootstrap builds the agent from real classes without loading any model."""
from ramayana_rag.agents.orchestrator import Orchestrator  # expected product
from ramayana_rag.bootstrap import build_agent, build_status_source  # the only wiring module
from ramayana_rag.config.settings import Settings  # paths and limits


def test_build_agent_returns_agent(tmp_path, monkeypatch):  # builds with every heavy class replaced
    import ramayana_rag.bootstrap as bootstrap  # module whose factories are patched

    class Dummy:  # accepts any construction call
        """Stands in for a heavy class."""

        def __init__(self, *args, **kwargs):  # swallow arguments
            """Ignore them."""

        def titles(self):  # asked for by the title search
            """Return no chapter titles."""
            return {}  # empty index

        def ids(self):  # asked for by the names of the book
            """Return no chapters."""
            return set()  # empty book

        def words(self):  # asked for by the coverage agent
            """Return no words."""
            return set()  # empty book

        def get(self, place):  # asked for by the critic
            """Return no chapter."""
            return None  # nothing stored

        def everything(self):  # asked for by the search
            """Return no sections."""
            return [], []  # nothing stored

    for name in ("SentenceTransformerEmbedder", "BM25KeywordIndex", "JsonParentStore", "CrossEncoderReranker"):  # heavy classes
        monkeypatch.setattr(bootstrap, name, Dummy)  # replace with the dummy
    monkeypatch.setattr("ramayana_rag.indexing.vector_store.ChromaVectorStore", Dummy)  # loaded only when it is needed
    settings = Settings(index_dir=tmp_path / "index")  # temporary index folder
    assert isinstance(build_agent(settings), Orchestrator)  # wiring produced the agent


def test_status_source_reports_missing_index(tmp_path):  # review focus 4
    settings = Settings(index_dir=tmp_path / "none")  # folder that does not exist
    status = build_status_source(settings, lambda url: False)()  # fake probe keeps the test offline
    assert status["index_ready"] is False and "ollama_ok" in status and status["hosted"] is False  # clear flags, no traceback
