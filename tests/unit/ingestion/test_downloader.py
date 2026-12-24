"""Tests for the Downloader, using fake HTTP functions so no network is touched."""
from ramayana_rag.ingestion.downloader import Downloader  # the class under test


def test_fetch_skips_existing_file(tmp_path):  # a cached file must prevent any request
    """The injected http_get is never called when dest exists."""
    dest = tmp_path / "book.txt"  # the cached destination
    dest.write_text("cached", encoding="utf-8")  # pre-create the file
    calls = []  # records every call the fake receives

    def fake_get(url):  # fake HTTP function that logs its use
        calls.append(url)  # note that the network would have been hit
        return "fresh"  # value that must never be written

    result = Downloader(fake_get).fetch("http://example.test/b", dest)  # fetch with a cached file
    assert calls == []  # no request was made
    assert result == dest  # the existing path is returned
    assert dest.read_text(encoding="utf-8") == "cached"  # the cached content is untouched


def test_fetch_writes_utf8(tmp_path):  # downloaded text must be stored as UTF-8
    """The fetched text lands in dest as UTF-8, creating parent folders."""
    dest = tmp_path / "nested" / "book.txt"  # parent folder does not exist yet
    text = "Rámáyan of Válmíki"  # text with diacritics
    result = Downloader(lambda url: text).fetch("http://example.test/b", dest)  # fake returns the text
    assert result == dest  # the destination path is returned
    assert dest.read_bytes() == text.encode("utf-8")  # bytes on disk are UTF-8
