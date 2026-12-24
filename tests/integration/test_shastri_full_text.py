"""Parses the real local copy of the translation; skipped when it is not on disk."""
import os  # reads the optional override path
from pathlib import Path  # path handling

import pytest  # skip and marker support

from ramayana_rag.config.settings import Settings  # default text folder
from ramayana_rag.ingestion.shastri_cleaner import clean_shastri  # front matter removal
from ramayana_rag.ingestion.shastri_parser import parse_shastri  # code under test

EXPECTED = {"Bala": 77, "Ayodhya": 119, "Aranya": 75, "Kishkindha": 67, "Sundara": 68, "Yuddha": 130, "Uttara": 111}  # chapters per book measured on the local copy


@pytest.mark.slow  # real data, kept out of quick runs
def test_full_text_has_seven_books_and_the_expected_chapter_counts():  # whole-book check
    override = os.environ.get("SHASTRI_RAW_TEXT")  # explicit path to the local copy
    path = Path(override) if override else Settings().text_dir / "shastri_full.txt"  # default local copy under data/
    if not path.exists():  # nothing to parse without the download
        pytest.skip("local Shastri text not present")  # skip instead of failing
    passages = parse_shastri(clean_shastri(path.read_text(encoding="utf-8", errors="replace")))  # clean then parse
    chapters: dict[str, set[int]] = {}  # chapter numbers met per book
    for p in passages:  # visit every passage
        chapters.setdefault(p.kanda, set()).add(p.sarga)  # remember this chapter
    assert list(chapters) == list(EXPECTED)  # seven books in order
    for name, count in EXPECTED.items():  # each book separately
        assert chapters[name] == set(range(1, count + 1)), name  # numbered 1..N with none missing
