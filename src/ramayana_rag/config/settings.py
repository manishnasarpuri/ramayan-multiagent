"""Central settings: model names, limits, server address and storage paths.

Read when the engine starts.
"""
import os  # read the model choice from the environment for comparison runs
from dataclasses import dataclass  # frozen record type
from functools import lru_cache  # caches the single Settings instance
from pathlib import Path  # path arithmetic for storage folders

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # settings.py sits three levels below the project root
DATA_DIR = PROJECT_ROOT / "data"  # parent of all generated data
HOSTED = os.environ.get("RAG_HOSTED", "0") == "1"  # on the internet
BOOK_DIR = DATA_DIR / "host" if HOSTED else DATA_DIR  # a host reads only the folder made by the pack command
WRITER = os.environ.get("RAG_WRITER", "local")  # who writes for visitors on a host: local (Ollama) or cloudflare
LONGEST_QUESTION = 2000  # letters; longer texts leave the model no room for the book


@dataclass(frozen=True)  # immutable so the shared instance cannot drift
class Settings:  # holds every tunable value in one place
    """Runtime configuration for the whole package."""

    generator_model: str = os.environ.get("RAG_MODEL", "gemma4:12b-it-qat")  # answering model, overridable for comparisons  # model that writes answers
    judge_model: str = os.environ.get("RAG_JUDGE_MODEL", os.environ.get("RAG_MODEL", "gemma4:12b-it-qat"))  # judging model, defaults to the answering model  # model that judges evidence and claims; same model as the generator
    ollama_url: str = "http://localhost:11434"  # local Ollama server address
    openai_model: str = os.environ.get("RAG_OPENAI_MODEL", "gpt-6-luna")  # used only after the reader has switched to OpenAI
    openai_effort: str = os.environ.get("RAG_OPENAI_EFFORT", "low")  # how much that model thinks before it writes; more is slower and costs more
    cloudflare_model: str = os.environ.get("RAG_CLOUDFLARE_MODEL", "@cf/google/gemma-4-26b-a4b-it")  # used only after the reader has switched to Cloudflare
    key_file: Path = PROJECT_ROOT / ".env"  # holds the keys of OpenAI and Cloudflare; never part of the repository
    ollama_context_tokens: int = int(os.environ.get("RAG_CONTEXT_TOKENS", "26624"))  # context window requested per call; Ollama's default of 4096 cut long prompts silently
    written_answer: bool = os.environ.get("RAG_WRITTEN_ANSWER", "0") == "1"  # turn the key points into text; slower, and no more accurate when tested
    evidence_words: int = int(os.environ.get("RAG_EVIDENCE_WORDS", "8000"))  # most words of the book put in one prompt
    chapter_words: int = 1200  # most words taken from one chapter; shorter chapters are read in full
    generator_think: str = os.environ.get("RAG_THINK", "off")  # reasoning effort for writing answers; "off" for models that have none
    section_words: int = 200  # length of an indexed section, enough to hold a scene
    section_step_words: int = 120  # words between two section starts, so neighbouring sections overlap
    notes_file: Path = BOOK_DIR / "notes" / "notes.json"  # short facts about every chapter, for quick answers
    question_log: Path | None = None if os.environ.get("RAG_QUESTION_LOG", "on") == "off" else DATA_DIR / "logs" / "questions.log"  # what happens with each question, in plain words
    host: str = "127.0.0.1"  # loopback only, never exposed to the network
    port: int = 8001  # web server port
    writer: str = WRITER  # used only when hosted; at home the reader chooses on the page
    hosted: bool = HOSTED  # on the internet: access codes, limits, no OpenAI and no log of questions
    page_host: str = os.environ.get("RAG_PAGE_HOST", "127.0.0.1")  # address of the page; another one is allowed only when hosted
    access_file: Path = PROJECT_ROOT / ".access"  # who may come in, as fingerprints; never part of the repository
    usage_file: Path = Path(os.environ.get("RAG_USAGE_FILE", str(DATA_DIR / "logs" / "usage.json")))  # questions of today, counted for each person
    daily_questions: int = int(os.environ.get("RAG_DAILY_QUESTIONS", "10" if WRITER == "cloudflare" else "30"))  # for each person when hosted
    questions_per_minute: int = int(os.environ.get("RAG_QUESTIONS_PER_MINUTE", "4"))  # for each person when hosted
    longest_line: int = int(os.environ.get("RAG_LONGEST_LINE", "8"))  # questions in the engine at the same time, waiting ones included
    longest_answer: float = float(os.environ.get("RAG_LONGEST_ANSWER", "600"))  # seconds for one question
    proxies: int = int(os.environ.get("RAG_PROXIES", "0"))  # servers of the host in front of the page; they report the address of a visitor
    journal_file: Path = Path(os.environ.get("RAG_JOURNAL", str(DATA_DIR / "logs" / "security.log")))  # security events, without questions
    daily_total: int = int(os.environ.get("RAG_DAILY_TOTAL", "40" if WRITER == "cloudflare" else "150"))  # for all visitors together; Cloudflare's free amount is enough for about 40 to 55
    page_port: int = 8503  # port of the Streamlit page
    data_dir: Path = DATA_DIR  # root of generated data
    text_dir: Path = DATA_DIR / "ramayana"  # cleaned source text
    storyteller_dir: Path = DATA_DIR / "models" / "storyteller"  # voice model that reads with feeling; without it the voice of the Mac reads
    index_dir: Path = Path(os.environ.get("RAG_INDEX_DIR", str(BOOK_DIR / "index_sections")))  # vector, keyword and parent stores that build writes and the app reads, overridable for comparisons
    embed_model: str = os.environ.get("RAG_EMBED_MODEL", "Qwen/Qwen3-Embedding-0.6B")  # embedding model, overridable for comparisons; must match the one the index was built with
    query_prefix: str = os.environ.get("RAG_QUERY_PREFIX", "Instruct: Given a question about the Ramayana, retrieve the passages that answer it\nQuery:")  # instruction this embedding model expects before a question
    rerank_model: str = os.environ.get("RAG_RERANK_MODEL", "BAAI/bge-reranker-v2-m3")  # cross-encoder that puts the found sections in order
    source_url: str = "https://archive.org/download/The.Ramayana.of.Valmiki.by.Hari.Prasad.Shastri/The.Ramayana.of.Valmiki.by.Hari.Prasad.Shastri_djvu.txt"  # archive.org plain OCR text of the Shastri translation, all seven kandas


@lru_cache(maxsize=1)  # build once, reuse on every call
def get_settings() -> Settings:  # accessor used by bootstrap and the CLI
    """Return the one shared Settings instance."""
    return Settings()  # defaults are the configuration
