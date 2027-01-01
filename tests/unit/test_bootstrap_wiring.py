"""Tests for the passage lookup and the ingestion pipeline wiring, using invented text."""
from dataclasses import replace  # builds a Settings copy with temp folders

import pytest  # expects a failure

from ramayana_rag import bootstrap  # wiring under test
from ramayana_rag.config.settings import Settings  # configuration
from ramayana_rag.domain.models import Chunk  # an invented section
from ramayana_rag.indexing.keyword_index import BM25KeywordIndex  # exact words
from ramayana_rag.indexing.parent_store import JsonParentStore  # store the lookup reads
from ramayana_rag.indexing.vector_store import ChromaVectorStore  # the database of the sections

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


def test_a_failed_build_leaves_the_old_index_alone(tmp_path):  # the app goes on working
    settings = temp_settings(tmp_path)  # temp settings
    settings.text_dir.mkdir(parents=True)  # the cache folder
    (settings.text_dir / bootstrap.RAW_FILE).write_text(SAMPLE, encoding="utf-8")  # cached source, so no download
    bootstrap.build_index(settings, FakeEmbedder())  # a good build
    class Broken:  # a model that fails in the middle
        """Stands for a full disk, no memory or Ctrl+C."""
        def embed(self, texts):  # called after the text was split
            """Stop the build."""
            raise KeyboardInterrupt  # as Ctrl+C does
    with pytest.raises(KeyboardInterrupt):  # it is not hidden
        bootstrap.build_index(settings, Broken())  # a bad build
    assert bootstrap.build_passage_lookup(settings)("Bala 1:2") == "Second invented paragraph about a hill."  # still there
    assert sorted(path.name for path in tmp_path.iterdir()) == ["index", "text"]  # half an index is not left behind


def test_a_new_index_takes_the_place_of_the_old_one(tmp_path):  # and can be searched
    settings = temp_settings(tmp_path)  # temp settings
    settings.text_dir.mkdir(parents=True)  # the cache folder
    (settings.text_dir / bootstrap.RAW_FILE).write_text(SAMPLE, encoding="utf-8")  # cached source, so no download
    settings.index_dir.mkdir(parents=True)  # an index folder left by an earlier build
    (settings.index_dir / bootstrap.PARENT_FILE).write_text('{"Old 9": "stale chapter"}', encoding="utf-8")  # invented stale parent record
    bootstrap.build_index(settings, FakeEmbedder())  # rebuild
    report = bootstrap.build_index(settings, FakeEmbedder())  # and once more in the same program
    sections, vectors = ChromaVectorStore(settings.index_dir / bootstrap.VECTOR_DIR).everything()  # read from the final place
    assert report.sargas == 2 and len(sections) == len(vectors) == report.chunks  # complete after the move
    assert bootstrap.build_passage_lookup(settings)("Old 9:1") is None  # the stale record is gone
    assert [path.name for path in settings.index_dir.parent.iterdir() if path.name.startswith("index")] == ["index"]  # nothing is left beside it


def test_a_host_gets_the_same_sections_without_the_database(tmp_path):  # the packed folder
    import numpy as np  # compares vectors
    home = replace(Settings(), data_dir=tmp_path, index_dir=tmp_path / "index_sections", notes_file=tmp_path / "notes" / "notes.json")  # an invented computer
    home.index_dir.mkdir()  # as after a build
    ChromaVectorStore(home.index_dir / bootstrap.VECTOR_DIR).add([Chunk("b-1", "Bala", 1, 1, 2, "A river.", "The river"), Chunk("b-2", "Bala", 2, 1, 1, "A hill.")], [[1.0, 0.0], [0.0, 1.0]])  # two sections
    BM25KeywordIndex(home.index_dir / bootstrap.KEYWORD_FILE).add([Chunk("b-1", "Bala", 1, 1, 2, "A river.", "The river")])  # exact words
    for name in (bootstrap.PARENT_FILE, "chapters.npz", "facts.npz"):  # the other files
        (home.index_dir / name).write_text(name)  # any content
    home.notes_file.parent.mkdir()  # their own folder
    home.notes_file.write_text("{}")  # no notes
    folder = bootstrap.pack(home)  # collected
    assert not [file for file in folder.rglob("*") if "chroma" in file.name or file.name == bootstrap.VECTOR_DIR] and (folder / "notes" / "notes.json").exists()  # nothing of the database
    here, there = bootstrap._sections(home), bootstrap._sections(replace(home, hosted=True, index_dir=folder / "index_sections"))  # from both places
    assert here[0] == there[0] and np.array_equal(here[1], there[1])  # the same
    host = replace(home, hosted=True, index_dir=folder / "index_sections")  # as the engine reads it there
    assert bootstrap._keywords(host).search("river", 1, None) == bootstrap._keywords(home).search("river", 1, None) != [] and not list(folder.rglob("*.pkl"))  # without a pickle file
    assert bootstrap.pack_is_whole(folder) and not bootstrap.pack_is_whole(tmp_path / "nowhere")  # complete, and none
    (folder / "extra.txt").write_text("x")  # somebody adds a file
    assert not bootstrap.pack_is_whole(folder)  # noticed
    (folder / "extra.txt").unlink()  # away again
    (folder / "notes" / "notes.json").write_text("{ }")  # or changes one
    assert not bootstrap.pack_is_whole(folder)  # noticed too


def test_the_app_starts_without_the_weak_packages():  # they are not installed on a host
    import subprocess  # a fresh program
    import sys  # the same Python
    code = "import sys; sys.modules.update(chromadb=None, orjson=None); import ramayana_rag.bootstrap, ramayana_rag.api.app, ramayana_rag.streamlit_app.door"  # any use of them would fail
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, env={"PYTHONPATH": "src", "PATH": ""}).returncode == 0  # it does not need them
    wanted = open("requirements-host.txt").read()  # what is installed there
    assert not any(line.startswith(("chromadb", "orjson")) for line in wanted.splitlines())  # neither of them


def test_the_switch_knows_all_three_models(tmp_path, monkeypatch):  # local, OpenAI and Cloudflare
    from ramayana_rag.bootstrap import build_choice  # wiring under test
    for name in ("OPENAI_API_KEY", "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"):  # nothing of this computer
        monkeypatch.delenv(name, raising=False)  # not set
    choice = build_choice(Settings(index_dir=tmp_path, key_file=tmp_path / ".env"))  # without any key
    for wanted, words in (("openai", "OPENAI_API_KEY"), ("cloudflare", "CLOUDFLARE_API_TOKEN")):  # both need one
        done, advice = choice.choose(wanted)  # try
        assert not done and words in advice and choice.current == "local"  # stays, and nothing was sent


def test_a_host_with_cloudflare_has_no_local_model(tmp_path, monkeypatch):  # there is no Ollama on Streamlit
    from ramayana_rag.llm.cloudflare_client import CloudflareChatModel  # the only writer there
    for name in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"):  # nothing of this computer
        monkeypatch.delenv(name, raising=False)  # not set
    settings = Settings(index_dir=tmp_path, key_file=tmp_path / ".env", hosted=True, writer="cloudflare")  # as on the host
    choice = bootstrap.build_choice(settings)  # its switch
    assert choice.current == "cloudflare" and choice.name == settings.cloudflare_model  # from the start
    model = bootstrap._switched(settings, choice, bootstrap._chat_model(settings))  # used by every agent
    assert isinstance(model._model, CloudflareChatModel)  # not a switch with a local model behind it
    status = bootstrap.build_status_source(settings, lambda url: pytest.fail("Ollama was asked"), choice)()  # must not happen
    assert status["model"] == "cloudflare" and status["hosted"] is True  # what the page is told


def test_the_local_model_stays_the_first_at_home(tmp_path):  # the setting is for a host only
    choice = bootstrap.build_choice(Settings(index_dir=tmp_path, key_file=tmp_path / ".env", writer="cloudflare"))  # not hosted
    assert choice.current == "local"  # nothing leaves the computer by accident
