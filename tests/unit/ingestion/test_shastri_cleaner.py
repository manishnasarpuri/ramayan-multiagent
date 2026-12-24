"""Unit tests for the Shastri cleaner, using small invented samples."""
import pytest  # raises check

from ramayana_rag.ingestion.shastri_cleaner import clean_shastri  # code under test

FRONT = "Title page\n\nCONTENTS\nBook  I— Alpha  Kanda\nCHAPTER  PAGE\n1. A thing  3\n\n"  # invented front matter with a contents-style book line


def test_clean_removes_front_matter():  # everything before the body heading goes
    raw = FRONT + "BOOK  I\n\nCHAPTER  1\n\nBody line.\n"  # front matter then a body
    cleaned = clean_shastri(raw)  # run the cleaner
    assert cleaned.startswith("BOOK I")  # the body heading is the first line
    assert "Title page" not in cleaned  # the front matter is gone
    assert "CONTENTS" not in cleaned  # so is the contents list


def test_clean_collapses_spacing_and_drops_page_furniture():  # OCR spacing and running heads are noise
    raw = FRONT + "BOOK I\n\nCHAPTER 1\n\nTHE    RAMAYANA    OF    VALMIKI\n\nOne  two   three.\n\n42\n\nBALA    KANDA\n\nNext.\n"  # invented page furniture
    cleaned = clean_shastri(raw)  # run the cleaner
    assert "One two three." in cleaned  # runs of spaces collapse
    assert "RAMAYANA" not in cleaned  # running head removed
    assert "KANDA" not in cleaned  # kanda running head removed
    assert "\n42\n" not in cleaned  # bare page number removed


def test_clean_raises_when_body_is_missing():  # junk input must fail loudly
    with pytest.raises(ValueError):  # expected failure
        clean_shastri("nothing that looks like a book\n")  # no body heading present
