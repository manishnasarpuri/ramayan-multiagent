"""Tests for the Settings dataclass."""
from ramayana_rag.config.settings import Settings, get_settings  # the class under test and its accessor


def test_the_prompt_fits_the_context():  # Ollama would cut a longer one without saying so
    """The largest prompt, at about six letters a word and three letters a token, leaves room for the reply."""
    s = Settings()  # build with defaults
    assert s.evidence_words * 6 // 3 + 4000 <= s.ollama_context_tokens  # paragraphs and reply together


def test_server_binds_localhost_only():  # the server must not be exposed on the network
    """The host is a loopback address."""
    assert Settings().host in ("127.0.0.1", "localhost")  # loopback only


def test_paths_live_under_project_root():  # data folders are derived from the project root
    """Data, text and index folders nest correctly."""
    s = Settings()  # build with defaults
    assert s.text_dir.parent == s.data_dir  # cleaned text sits in data/
    assert s.index_dir.parent == s.data_dir  # indexes sit in data/


def test_get_settings_returns_one_instance():  # the accessor is a singleton
    """Repeated calls return the same object."""
    assert get_settings() is get_settings()  # cached instance
