"""Slow test: the wired pipeline indexes the local copy of the book with a fake embedder."""
from dataclasses import replace  # builds a Settings copy with a temp index folder

import pytest  # marker and skip support

from ramayana_rag import bootstrap  # wiring under test
from ramayana_rag.config.settings import DATA_DIR, Settings  # real text location


class FakeEmbedder:  # implements the Embedder protocol
    """Returns a fixed small vector so no model is loaded."""

    def embed(self, texts):  # one vector per text
        """Return a constant vector per text."""
        return [[1.0, 0.0, 0.0] for _ in texts]  # storage only, no search quality needed


@pytest.mark.slow  # reads a large local file
def test_local_text_builds_all_seven_kandas(tmp_path):  # end-to-end wiring on the real text
    raw = DATA_DIR / "ramayana" / bootstrap.RAW_FILE  # local, git-ignored copy
    if not raw.exists():  # the book is never committed
        pytest.skip("local text not present")  # nothing to test against
    settings = replace(Settings(), index_dir=tmp_path / "index")  # read real text, write to temp
    report = bootstrap.build_pipeline(settings, embedder=FakeEmbedder()).run()  # full pipeline
    assert report.passages > 1000  # a whole book yields many paragraphs
    lookup = bootstrap.build_passage_lookup(settings)  # read back through the lookup
    for kanda in ("Bala", "Ayodhya", "Aranya", "Kishkindha", "Sundara", "Yuddha", "Uttara"):  # every book present
        assert lookup(f"{kanda} 1:1")  # first paragraph of each kanda exists
