"""The only module that creates concrete classes and wires them together.

Runs once, when the engine starts, and connects the agents with the search, the models and the stores.
"""
import json  # texts of all chapters
import re  # parses citation-style passage ids
import shutil  # removes the old index folder before a rebuild
import time  # waits while a question is answered
from dataclasses import replace  # the same settings with another folder
from pathlib import Path  # type of the cached text location
from typing import Callable  # type of the status function

import httpx  # used only by the default Ollama probe

from ramayana_rag.agents.checker import CheckerAgent  # compares with the book
from ramayana_rag.agents.coverage import CoverageAgent  # finds gaps
from ramayana_rag.agents.critic import CriticAgent  # checks who says what
from ramayana_rag.agents.feeling import FeelingAgent  # finds moving paragraphs
from ramayana_rag.agents.picture import PictureAgent  # looks at pictures
from ramayana_rag.agents.research import ResearchAgent  # finds paragraphs
from ramayana_rag.agents.orchestrator import Orchestrator  # the orchestrator
from ramayana_rag.agents.wisdom import WisdomAgent  # finds teachings
from ramayana_rag.agents.writer import WriterAgent  # writes the answer
from ramayana_rag.config.settings import Settings  # paths, models and limits
from ramayana_rag.domain.protocols import ChatModel, Embedder  # types of the injectable parts
from ramayana_rag.indexing.builder import BuildReport, IndexBuilder  # writes all three stores
from ramayana_rag.indexing.embedder import SentenceTransformerEmbedder  # real embedder
from ramayana_rag.indexing.keyword_index import BM25KeywordIndex  # real keyword index
from ramayana_rag.indexing.note_store import NoteStore  # notes for quick answers
from ramayana_rag.indexing.parent_store import JsonParentStore  # real parent store
from ramayana_rag.indexing.vector_store import ChromaVectorStore  # real vector store
from ramayana_rag.ingestion.note_writer import NoteWriter  # short facts about each chapter
from ramayana_rag.ingestion.section_chunker import SectionChunker  # overlapping sections with chapter titles
from ramayana_rag.ingestion.downloader import Downloader  # fetches and caches the source
from ramayana_rag.ingestion.pipeline import IngestionPipeline  # orders the ingestion steps
from ramayana_rag.ingestion.shastri_cleaner import clean_shastri  # strips front matter and page furniture
from ramayana_rag.ingestion.shastri_parser import parse_shastri  # finds kandas, chapters and paragraphs
from ramayana_rag.llm.errors import LLMUnavailableError  # a connection test that failed
from ramayana_rag.llm.model_choice import LOCAL, OPENAI, ChosenModel, ModelChoice  # the switch between the models
from ramayana_rag.llm.ollama_client import OllamaChatModel, httpx_post  # real chat model and transport
from ramayana_rag.llm.openai_client import OpenAIChatModel, read_key  # the other chat model
from ramayana_rag.retrieval.aliases import ALIASES  # spellings used in questions
from ramayana_rag.retrieval.book_names import BookNames  # tells names from other words
from ramayana_rag.retrieval.hierarchical import HierarchicalSearch  # chapters, then sections, then paragraphs
from ramayana_rag.retrieval.reranker import CrossEncoderReranker  # puts texts in order
from ramayana_rag.reasoning.answerer import Answerer  # answer writer
from ramayana_rag.reasoning.conversation import ConversationAgent, Rewriter  # remembers recent questions
from ramayana_rag.voice.listener import Listener  # spoken questions
from ramayana_rag.voice.names import NameFixer  # names in spoken questions

VECTOR_DIR = "vectors"  # folder of the vector store inside the index folder
KEYWORD_FILE = "keywords.pkl"  # keyword index file inside the index folder
PARENT_FILE = "parents.json"  # parent store file inside the index folder
RAW_FILE = "shastri_full.txt"  # cached source text inside the text folder
PASSAGE_ID = re.compile(r"^(.+ \d+):(\d+)$")  # citation-style id: sarga id, colon, paragraph number


def _chat_model(settings: Settings) -> OllamaChatModel:  # the client every model step uses
    """Return the model client for the configured models."""
    return OllamaChatModel(httpx_post, settings.generator_model, settings.judge_model, settings.ollama_url, settings.ollama_context_tokens, settings.generator_think)  # light, so one per use is fine


def _steadier_model(settings: Settings) -> OllamaChatModel:  # for a second try
    """Return the same model with settings that keep it from repeating itself without end."""
    return OllamaChatModel(httpx_post, settings.generator_model, settings.judge_model, settings.ollama_url, settings.ollama_context_tokens,  # as usual
                           options={"temperature": 0.2, "repeat_penalty": 1.1, "seed": 1, "num_predict": 1500})  # a little chance, and a cost for repeating


def _openai_model(settings: Settings) -> OpenAIChatModel:  # used only after the switch
    """Return the client for OpenAI; the key is read when it is needed."""
    return OpenAIChatModel(settings.openai_model, lambda: read_key(settings.key_file), settings.openai_effort)  # sends nothing yet


def _test_ollama(settings: Settings) -> None:  # before switching back
    """Raise when the local model cannot be used."""
    try:  # the server may be down
        reply = httpx.get(settings.ollama_url.rstrip("/") + "/api/tags", timeout=5.0)  # a quick list-models call
        installed = {model["name"] for model in reply.raise_for_status().json()["models"]}  # what is there
    except (httpx.HTTPError, ValueError, KeyError) as error:  # no answer, or a strange one
        raise LLMUnavailableError(f"Ollama: {error}") from error  # with the usual advice
    if settings.generator_model not in installed:  # the server runs, but without the model
        raise LLMUnavailableError("model missing", f"The model {settings.generator_model} is not installed in Ollama.")  # say so


def build_choice(settings: Settings) -> ModelChoice:  # one for the whole engine
    """Return the switch between the local model and OpenAI, with a connection test for each."""
    return ModelChoice({LOCAL: settings.generator_model, OPENAI: settings.openai_model}, {LOCAL: lambda: _test_ollama(settings), OPENAI: _openai_model(settings).test})  # starts with the local one


def _switched(settings: Settings, choice: ModelChoice | None, local: OllamaChatModel) -> ChatModel:  # for every step of answering
    """Return a model that follows the switch, or the local one when there is no switch."""
    return ChosenModel(choice, {LOCAL: local, OPENAI: _openai_model(settings)}) if choice else local  # tests and measurements use no switch


def build_conversations(settings: Settings, choice: ModelChoice | None = None) -> ConversationAgent:  # composition root for the engine
    """Return the agent wrapped with a memory of recent questions."""
    return ConversationAgent(build_agent(settings, choice), Rewriter(_switched(settings, choice, _chat_model(settings))), lambda: choice.name if choice else settings.generator_model)  # memory around the usual steps


def build_search(settings: Settings) -> HierarchicalSearch:  # also used alone, to test the search
    """Load the models and stores of the hierarchical search; it uses no language model."""
    keywords = BM25KeywordIndex(settings.index_dir / KEYWORD_FILE)  # exact words, and the title of every chapter
    return HierarchicalSearch(SentenceTransformerEmbedder(settings.embed_model, settings.query_prefix), CrossEncoderReranker(settings.rerank_model), keywords,  # small models
                              ChromaVectorStore(settings.index_dir / VECTOR_DIR).everything(), JsonParentStore(settings.index_dir / PARENT_FILE), keywords.titles(),  # the levels of the book
                              NoteStore(settings.notes_file), settings.index_dir, settings.evidence_words, settings.chapter_words)  # facts and limits


def build_agent(settings: Settings, choice: ModelChoice | None = None) -> Orchestrator:  # composition root for answering
    """Create every agent and return the team."""
    chat = _switched(settings, choice, _chat_model(settings))  # used by the writer, and for pictures
    words = BM25KeywordIndex(settings.index_dir / KEYWORD_FILE).words()  # every word of the book
    parents = JsonParentStore(settings.index_dir / PARENT_FILE)  # the full text, for the names in it and for the critic
    book = BookNames(map(parents.get, parents.ids()), ALIASES)  # so that a question may be typed in small letters
    return Orchestrator(ResearchAgent(build_search(settings)), CoverageAgent(words, book.names), WriterAgent(Answerer(chat, settings.written_answer, _switched(settings, choice, _steadier_model(settings)))), CheckerAgent(), PictureAgent(chat), FeelingAgent(), CriticAgent(parents.get), WisdomAgent(), book.capitals)  # one job each


def _probe_ollama(url: str) -> bool:  # default reachability check
    """Return True if the Ollama server answers."""
    try:  # the server may be down
        return httpx.get(url.rstrip("/") + "/api/tags", timeout=2.0).status_code == 200  # a quick list-models call
    except httpx.HTTPError:  # connection refused or timed out
        return False  # report down instead of raising


def build_status_source(settings: Settings, probe: Callable[[str], bool] = _probe_ollama, choice: ModelChoice | None = None) -> Callable[[], dict]:  # status for the UI
    """Return a function that reports whether the index and the model server are ready."""

    notes = NoteStore(settings.notes_file)  # grows while the notes command runs
    chapters = JsonParentStore(settings.index_dir / PARENT_FILE).ids()  # every chapter of the book

    def status() -> dict:  # called on each status request
        """Return the readiness flags."""
        index_ready = (settings.index_dir / PARENT_FILE).exists()  # the parent file is written last by the builder
        noted = notes.places()  # chapters with notes
        return {"index_ready": index_ready, "ollama_ok": probe(settings.ollama_url), "chapters_noted": len(noted), "chapters": len(chapters), "quick_ready": bool(chapters) and len(chapters - noted) * 100 <= len(chapters),  # plain flags, no traceback
                "model": choice.current if choice else LOCAL, "model_name": choice.name if choice else settings.generator_model}  # who writes the answers

    return status  # the closure the API layer will call


def _http_get_text(url: str) -> str:  # default transport for the downloader
    """Return the body of the URL as text."""
    response = httpx.get(url, timeout=120.0, follow_redirects=True)  # the archive host redirects to a storage server
    response.raise_for_status()  # turn HTTP error codes into exceptions
    return response.text  # decoded text body


def _is_book(text: str) -> bool:  # looks for its beginning
    """Return True when a text holds the book, and not a notice of the archive."""
    try:  # the cleaner needs the first heading
        return bool(clean_shastri(text))  # there it is
    except ValueError:  # no such heading
        return False  # something else


def build_index(settings: Settings, embedder: Embedder | None = None) -> BuildReport:  # the build command
    """Build a new index beside the old one and put it in its place only when it is complete, so that a failed build changes nothing."""
    home, name = settings.index_dir.parent, settings.index_dir.name  # the new one is built next door
    for left in [*home.glob(f"{name}.new-*"), home / f"{name}.old"]:  # from a build that was switched off in the middle
        shutil.rmtree(left, ignore_errors=True)  # of no use
    new, old = home / f"{name}.new-{time.time_ns()}", home / f"{name}.old"  # a name of its own, because the database remembers folders
    try:  # it may take minutes, and may fail
        report = build_pipeline(replace(settings, index_dir=new), embedder).run()  # every step
        if settings.index_dir.exists():  # not the first build
            settings.index_dir.rename(old)  # out of the way
        new.rename(settings.index_dir)  # from now on it is used
    finally:  # also after Ctrl+C
        shutil.rmtree(new, ignore_errors=True)  # half an index is of no use; nothing is there after a good build
    shutil.rmtree(old, ignore_errors=True)  # no longer needed
    return report  # what was written


def build_pipeline(settings: Settings, embedder: Embedder | None = None) -> IngestionPipeline:  # composition root for building
    """Create the ingestion pipeline with real stores; the embedder may be replaced in tests."""
    chosen = embedder or SentenceTransformerEmbedder(settings.embed_model, settings.query_prefix)  # load the real model only when none is given
    shutil.rmtree(settings.index_dir, ignore_errors=True)  # stores only add, so chunks from an earlier build would otherwise linger beside the new ones
    builder = IndexBuilder(  # writes vectors, keywords and parent text
        ChromaVectorStore(settings.index_dir / VECTOR_DIR),  # semantic store
        BM25KeywordIndex(settings.index_dir / KEYWORD_FILE),  # keyword store
        JsonParentStore(settings.index_dir / PARENT_FILE),  # parent store
        chosen)  # shared embedder
    chunker = SectionChunker(settings.section_words, settings.section_step_words)  # size limits from settings
    return IngestionPipeline(  # hand every step to the pipeline
        Downloader(_http_get_text, _is_book), chunker, builder,  # fetch, split, write
        settings.source_url, settings.text_dir / RAW_FILE,  # where from and where cached
        lambda path: Path(path).read_text(encoding="utf-8"),  # load the cached file
        clean_shastri, parse_shastri)  # steps that fit the Shastri OCR text


def build_note_writer(settings: Settings) -> NoteWriter:  # composition root for the notes command
    """Create the note writer; it waits while the engine, when one is running, answers a question."""
    def give_way() -> None:  # called before every chapter
        """Return once no question is being answered."""
        try:  # the engine may not be running
            while httpx.get(f"http://{settings.host}:{settings.port}/api/status", timeout=5.0).json().get("busy"):  # someone is waiting for an answer
                time.sleep(2)  # look again soon
        except (httpx.HTTPError, ValueError):  # no engine, so nobody to wait for
            return  # go on

    return NoteWriter(_chat_model(settings), _steadier_model(settings), JsonParentStore(settings.index_dir / PARENT_FILE), BM25KeywordIndex(settings.index_dir / KEYWORD_FILE).titles(), NoteStore(settings.notes_file), give_way)  # wired


def build_listener(settings: Settings) -> Listener:  # spoken questions
    """Return the part that turns a recording into text, knowing the names of the book."""
    book = settings.index_dir / PARENT_FILE  # every chapter
    texts = json.loads(book.read_text(encoding="utf-8")).values() if book.exists() else ()  # nothing before the build
    return Listener(settings.data_dir / "bin" / "listen", NameFixer(texts, ALIASES))  # the helper is made on first use


def build_passage_lookup(settings: Settings) -> Callable[[str], str | None]:  # passage text for the citation panel
    """Return a function mapping an id such as 'Ayodhya 12:4' to that paragraph's text, or None."""
    parents = JsonParentStore(settings.index_dir / PARENT_FILE)  # sarga text saved by the builder

    def lookup(passage_id: str) -> str | None:  # called per citation click
        """Return the paragraph text, or None when the id or paragraph is unknown."""
        match = PASSAGE_ID.match(passage_id)  # split the id into sarga id and paragraph number
        if match is None:  # not shaped like an id
            return None  # nothing to look up
        sarga_text = parents.get(match.group(1))  # whole sarga text
        number = int(match.group(2))  # paragraph number, counted from 1
        if sarga_text is None or number < 1:  # unknown sarga or impossible paragraph number
            return None  # no such passage
        paragraphs = sarga_text.split("\n\n")  # the builder joined paragraphs with a blank line
        return paragraphs[number - 1] if number <= len(paragraphs) else None  # None when past the last paragraph

    return lookup  # the closure the API layer will call
