"""The only module that creates concrete classes and wires them together.

Runs once, when the engine starts, and connects the agents with the search, the models and the stores.
"""
import hashlib  # fingerprints of the packed files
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
from ramayana_rag.agents.translator import TranslatorAgent  # other languages than English
from ramayana_rag.agents.wisdom import WisdomAgent  # finds teachings
from ramayana_rag.agents.writer import WriterAgent  # writes the answer
from ramayana_rag.config.settings import Settings  # paths, models and limits
from ramayana_rag.domain.protocols import ChatModel, Embedder  # types of the injectable parts
from ramayana_rag.indexing.builder import BuildReport, IndexBuilder  # writes all three stores
from ramayana_rag.indexing.embedder import SentenceTransformerEmbedder  # real embedder
from ramayana_rag.indexing.keyword_index import BM25KeywordIndex  # real keyword index
from ramayana_rag.indexing.note_store import NoteStore  # notes for quick answers
from ramayana_rag.indexing.parent_store import JsonParentStore  # real parent store
from ramayana_rag.indexing import section_file  # the same sections without a database, for a host
from ramayana_rag.ingestion.note_writer import NoteWriter  # short facts about each chapter
from ramayana_rag.ingestion.section_chunker import SectionChunker  # overlapping sections with chapter titles
from ramayana_rag.ingestion.downloader import Downloader  # fetches and caches the source
from ramayana_rag.ingestion.pipeline import IngestionPipeline  # orders the ingestion steps
from ramayana_rag.ingestion.shastri_cleaner import clean_shastri  # strips front matter and page furniture
from ramayana_rag.ingestion.shastri_parser import parse_shastri  # finds kandas, chapters and paragraphs
from ramayana_rag.llm.cloudflare_client import ACCOUNT_NAME, TOKEN_NAME, CloudflareChatModel  # Gemma at Cloudflare
from ramayana_rag.llm.errors import LLMUnavailableError  # a connection test that failed
from ramayana_rag.llm.guarded import GuardedModel  # leaves a failing model alone
from ramayana_rag.llm.model_choice import CLOUDFLARE, LOCAL, OPENAI, ChosenModel, ModelChoice  # the switch between the models
from ramayana_rag.llm.ollama_client import OllamaChatModel, httpx_post  # real chat model and transport
from ramayana_rag.llm.openai_client import OpenAIChatModel, read_key  # the other chat model
from ramayana_rag.resilience.breaker import CircuitBreaker  # one for each service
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
KEYWORD_TEXT = "keywords.json"  # the same on a host
SUMS_FILE = "checksums.json"  # fingerprints of the packed files
PARENT_FILE = "parents.json"  # parent store file inside the index folder
RAW_FILE = "shastri_full.txt"  # cached source text inside the text folder
BREAKERS = {LOCAL: CircuitBreaker("Ollama"), OPENAI: CircuitBreaker("OpenAI"), CLOUDFLARE: CircuitBreaker("Cloudflare")}  # shared by all agents, because they ask the same services
PASSAGE_ID = re.compile(r"^(.+ \d+):(\d+)$")  # citation-style id: sarga id, colon, paragraph number


def _chat_model(settings: Settings) -> OllamaChatModel:  # the client every model step uses
    """Return the model client for the configured models."""
    return OllamaChatModel(httpx_post, settings.generator_model, settings.judge_model, settings.ollama_url, settings.ollama_context_tokens, settings.generator_think)  # light, so one per use is fine


def _steadier_model(settings: Settings) -> OllamaChatModel:  # for a second try
    """Return the same model with settings that keep it from repeating itself without end."""
    return OllamaChatModel(httpx_post, settings.generator_model, settings.judge_model, settings.ollama_url, settings.ollama_context_tokens,  # as usual
                           options={"temperature": 0.2, "repeat_penalty": 1.1, "seed": 1, "num_predict": 1500})  # a little chance, and a cost for repeating


def _freer_model(settings: Settings) -> OllamaChatModel:  # for a second translation
    """Return the same model with a little chance, so that it does not repeat a slip."""
    return OllamaChatModel(httpx_post, settings.generator_model, settings.judge_model, settings.ollama_url, settings.ollama_context_tokens, options={"temperature": 0.5, "seed": 1})  # the same chance every time


def _openai_model(settings: Settings) -> OpenAIChatModel:  # used only after the switch
    """Return the client for OpenAI; the key is read when it is needed."""
    return OpenAIChatModel(settings.openai_model, lambda: read_key(settings.key_file), settings.openai_effort)  # sends nothing yet


def _cloudflare_model(settings: Settings, chance: float = 0.0) -> CloudflareChatModel:  # used only after the switch
    """Return the client for Cloudflare; token and account are read when they are needed."""
    return CloudflareChatModel(settings.cloudflare_model, lambda: read_key(settings.key_file, TOKEN_NAME), lambda: read_key(settings.key_file, ACCOUNT_NAME), chance, settings.hosted)  # sends nothing yet


def _only_cloudflare(settings: Settings) -> bool:  # such as on Streamlit, where no Ollama can run
    """Return True when visitors are answered by Cloudflare and there is no local model at all."""
    return settings.hosted and settings.writer == CLOUDFLARE  # at home the reader chooses


def writer_is_ready(settings: Settings) -> bool:  # before the engine of a host starts
    """Return False when Cloudflare has to write, but its token or account is missing."""
    return not _only_cloudflare(settings) or all(read_key(settings.key_file, name) for name in (TOKEN_NAME, ACCOUNT_NAME))  # sends nothing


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
    """Return the switch between the local model, OpenAI and Cloudflare, with a connection test for each."""
    def tested(service: str, test: Callable[[], None]) -> Callable[[], None]:  # a good test ends the pause
        """Return a connection test that also closes the breaker of the service."""
        def run() -> None:  # called when the reader moves the switch
            """Test, and trust the service again."""
            test()  # raises when something is wrong
            BREAKERS[service].good()  # it answers
        return run  # for the switch

    if _only_cloudflare(settings):  # nothing to choose
        return ModelChoice({CLOUDFLARE: settings.cloudflare_model}, {}, CLOUDFLARE)  # from the start
    return ModelChoice({LOCAL: settings.generator_model, OPENAI: settings.openai_model, CLOUDFLARE: settings.cloudflare_model}, {LOCAL: tested(LOCAL, lambda: _test_ollama(settings)), OPENAI: tested(OPENAI, _openai_model(settings).test), CLOUDFLARE: tested(CLOUDFLARE, _cloudflare_model(settings).test)})  # starts with the local one


def _switched(settings: Settings, choice: ModelChoice | None, local: OllamaChatModel, chance: float = 0.0) -> ChatModel:  # for every step of answering
    """Return a model that follows the switch, or the local one when there is no switch."""
    if _only_cloudflare(settings):  # the local one is not there
        return GuardedModel(_cloudflare_model(settings, chance), BREAKERS[CLOUDFLARE])  # no way back to it
    guarded = GuardedModel(local, BREAKERS[LOCAL])  # left alone when it fails again and again
    return ChosenModel(choice, {LOCAL: guarded, OPENAI: GuardedModel(_openai_model(settings), BREAKERS[OPENAI]), CLOUDFLARE: GuardedModel(_cloudflare_model(settings, chance), BREAKERS[CLOUDFLARE])}) if choice else guarded  # tests and measurements use no switch


def build_conversations(settings: Settings, choice: ModelChoice | None = None) -> ConversationAgent:  # the team with a memory
    """Return the agent wrapped with a memory of recent questions."""
    return ConversationAgent(build_agent(settings, choice), Rewriter(_switched(settings, choice, _chat_model(settings))), lambda: choice.name if choice else settings.generator_model)  # memory around the usual steps


def build_translator(settings: Settings, choice: ModelChoice | None = None) -> TranslatorAgent:  # what the engine talks to
    """Return the whole team, able to understand and answer in other languages."""
    return TranslatorAgent(build_conversations(settings, choice), _switched(settings, choice, _chat_model(settings)), lambda: choice.name if choice else settings.generator_model, _switched(settings, choice, _freer_model(settings), 0.5))  # around memory and agents


def _sections(settings: Settings):  # the lowest level of the search
    """Return every section with its vector: from the vector database, or on a host from a plain file."""
    if settings.hosted:  # the database is not even installed there
        return section_file.load(settings.index_dir / section_file.SECTION_FILE)  # made by the pack command
    from ramayana_rag.indexing.vector_store import ChromaVectorStore  # real vector store
    return ChromaVectorStore(settings.index_dir / VECTOR_DIR).everything()  # on the owner's computer


def _keywords(settings: Settings) -> BM25KeywordIndex:  # exact words
    """Return the keyword index, on a host from plain text."""
    return BM25KeywordIndex(settings.index_dir / (KEYWORD_TEXT if settings.hosted else KEYWORD_FILE))  # a pickle file could run something


def _sums(folder: Path) -> dict[str, str]:  # for packing and for checking
    """Return the fingerprint of every file in the packed folder by its place there."""
    return {str(file.relative_to(folder)): hashlib.sha256(file.read_bytes()).hexdigest() for file in sorted(folder.rglob("*")) if file.is_file() and file.name != SUMS_FILE}  # all but the list itself


def pack_is_whole(folder: Path) -> bool:  # before a host starts
    """Return True when the packed folder holds exactly the files that were packed, unchanged."""
    try:  # there may be no folder
        return json.loads((folder / SUMS_FILE).read_text(encoding="utf-8")) == _sums(folder)  # nothing missing, changed or added
    except (OSError, ValueError):  # not packed, or damaged
        return False  # it must not be used


def pack(settings: Settings) -> Path:  # before the app is put on a host
    """Copy what a host needs into a folder of its own and return it: the index without the database, and the chapter notes."""
    folder = settings.data_dir / "host"  # never part of the repository
    shutil.rmtree(folder, ignore_errors=True)  # an earlier one may be old
    (folder / settings.index_dir.name).mkdir(parents=True)  # the same names as here
    for name in (PARENT_FILE, "chapters.npz", "facts.npz"):  # as they are
        shutil.copy2(settings.index_dir / name, folder / settings.index_dir.name / name)  # unchanged
    section_file.save(folder / settings.index_dir.name / section_file.SECTION_FILE, *_sections(replace(settings, hosted=False)))  # in place of the database
    _keywords(settings).save_as_text(folder / settings.index_dir.name / KEYWORD_TEXT)  # in place of the pickle file
    (folder / settings.notes_file.parent.name).mkdir()  # the notes have a folder of their own
    shutil.copy2(settings.notes_file, folder / settings.notes_file.parent.name / settings.notes_file.name)  # for the upper level of the search
    (folder / SUMS_FILE).write_text(json.dumps(_sums(folder)), encoding="utf-8")  # last, so that a half folder is noticed
    return folder  # to be uploaded


def build_search(settings: Settings) -> HierarchicalSearch:  # also used alone, to test the search
    """Load the models and stores of the hierarchical search; it uses no language model."""
    keywords = _keywords(settings)  # exact words, and the title of every chapter
    return HierarchicalSearch(SentenceTransformerEmbedder(settings.embed_model, settings.query_prefix), CrossEncoderReranker(settings.rerank_model), keywords,  # small models
                              _sections(settings), JsonParentStore(settings.index_dir / PARENT_FILE), keywords.titles(),  # the levels of the book
                              NoteStore(settings.notes_file), settings.index_dir, settings.evidence_words, settings.chapter_words)  # facts and limits


def build_agent(settings: Settings, choice: ModelChoice | None = None) -> Orchestrator:  # composition root for answering
    """Create every agent and return the team."""
    chat = _switched(settings, choice, _chat_model(settings))  # used by the writer, and for pictures
    words = _keywords(settings).words()  # every word of the book
    parents = JsonParentStore(settings.index_dir / PARENT_FILE)  # the full text, for the names in it and for the critic
    book = BookNames(map(parents.get, parents.ids()), ALIASES)  # so that a question may be typed in small letters
    return Orchestrator(ResearchAgent(build_search(settings)), CoverageAgent(words, book.names), WriterAgent(Answerer(chat, settings.written_answer, _switched(settings, choice, _steadier_model(settings), 0.2))), CheckerAgent(), PictureAgent(chat), FeelingAgent(), CriticAgent(parents.get), WisdomAgent(), book.capitals)  # one job each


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
        return {"index_ready": index_ready, "ollama_ok": not _only_cloudflare(settings) and probe(settings.ollama_url), "chapters_noted": len(noted), "chapters": len(chapters), "quick_ready": bool(chapters) and len(chapters - noted) * 100 <= len(chapters),  # plain flags, no traceback
                "model": choice.current if choice else LOCAL, "model_name": choice.name if choice else settings.generator_model, "hosted": settings.hosted}  # who writes the answers, and for whom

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
    from ramayana_rag.indexing.vector_store import ChromaVectorStore  # real vector store, only needed for building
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
