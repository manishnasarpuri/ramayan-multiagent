"""Tests for the passage lookup and the ingestion pipeline wiring, using invented text."""
from dataclasses import replace  # builds a Settings copy with temp folders

from ramayana_rag import bootstrap  # wiring under test
from ramayana_rag.config.settings import Settings  # configuration
from ramayana_rag.indexing.parent_store import JsonParentStore  # store the lookup reads

SAMPLE = "\n\n".join([  # blank-line separated blocks, like the OCR source
    "Front matter that must be dropped.",  # before the first book heading
    "BOOK I",  # first book heading
    "CHAPTER 1",  # first chapter heading
    "First invented paragraph about a river.",  # chapter 1, paragraph 1
    "Second invented paragraph about a hill.",  # chapter 1, paragraph 2
    "CHAPTER 2",  # second chapter heading
    "Only paragraph of the second chapter.",  # chapter 2, paragraph 1
    "GLOSSARY",  # back matter marker that ends the book
]) + "\n"  # final newline


class FakeEmbedder:  # implements the Embedder protocol
    """Returns a fixed small vector for every text."""

    def embed(self, texts):  # one vector per text
        """Return a constant three-dimensional vector per text."""
        return [[1.0, 0.0, 0.0] for _ in texts]  # enough for storage tests

    def embed_query(self, query):  # question side of the protocol
        """Return the vector of one text."""
        return self.embed([query])[0]  # same as a passage here


def temp_settings(tmp_path):  # settings with temp folders
    """Return Settings whose text and index folders are temp folders."""
    return replace(Settings(), text_dir=tmp_path / "text", index_dir=tmp_path / "index")  # isolated storage


def test_passage_lookup_returns_one_paragraph(tmp_path):  # id to paragraph text
    settings = temp_settings(tmp_path)  # temp settings
    store = JsonParentStore(settings.index_dir / bootstrap.PARENT_FILE)  # write a parent record
    store.put("Ayodhya 12", "para one\n\npara two\n\npara three")  # three paragraphs
    lookup = bootstrap.build_passage_lookup(settings)  # the function under test
    assert lookup("Ayodhya 12:2") == "para two"  # paragraph numbers start at 1


def test_passage_lookup_unknown_ids_give_none(tmp_path):  # bad ids never raise
    settings = temp_settings(tmp_path)  # temp settings
    JsonParentStore(settings.index_dir / bootstrap.PARENT_FILE).put("Ayodhya 12", "only")  # one paragraph
    lookup = bootstrap.build_passage_lookup(settings)  # the function under test
    assert lookup("Ayodhya 99:1") is None  # unknown sarga
    assert lookup("Ayodhya 12:5") is None  # paragraph out of range
    assert lookup("Ayodhya 12:0") is None  # paragraph numbers start at 1
    assert lookup("nonsense") is None  # not an id at all


def test_pipeline_uses_shastri_cleaner_and_parser(tmp_path):  # ruling 1 wiring
    settings = temp_settings(tmp_path)  # temp settings
    settings.text_dir.mkdir(parents=True)  # the cache folder
    (settings.text_dir / bootstrap.RAW_FILE).write_text(SAMPLE, encoding="utf-8")  # cached source, so no download
    pipeline = bootstrap.build_pipeline(settings, embedder=FakeEmbedder())  # real stores, fake embedder
    report = pipeline.run()  # run all steps
    assert report.sargas == 2  # two chapters parsed
    assert report.passages == 3  # three paragraphs parsed
    lookup = bootstrap.build_passage_lookup(settings)  # read back through the lookup
    assert lookup("Bala 1:2") == "Second invented paragraph about a hill."  # stored and retrievable


def test_rebuild_discards_stale_chunks_from_an_earlier_build(tmp_path):  # old chunks must not survive a rebuild
    settings = temp_settings(tmp_path)  # temp settings
    settings.text_dir.mkdir(parents=True)  # the cache folder
    (settings.text_dir / bootstrap.RAW_FILE).write_text(SAMPLE, encoding="utf-8")  # cached source, so no download
    settings.index_dir.mkdir(parents=True)  # an index folder left by an earlier build
    (settings.index_dir / bootstrap.PARENT_FILE).write_text('{"Old 9": "stale chapter"}', encoding="utf-8")  # invented stale parent record
    bootstrap.build_pipeline(settings, embedder=FakeEmbedder()).run()  # rebuild
    assert bootstrap.build_passage_lookup(settings)("Old 9:1") is None  # the stale record is gone
