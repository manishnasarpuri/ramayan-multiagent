"""Tests for how the evidence is shown to the models."""
from dataclasses import replace  # adds a title to a hit

from ramayana_rag.reasoning.prompts import format_evidence  # function under test
from tests.unit.reasoning.fakes import make_hit  # builds search results


def test_chapter_title_is_shown_once():  # heading above the paragraphs
    hits = [replace(make_hit(start=n, end=n, text=t), title="Rama departs") for n, t in ((4, "four"), (5, "five"))]  # two paragraphs of one chapter
    shown = format_evidence(hits)  # prompt text
    assert shown.count("Rama departs") == 1 and "[Ayodhya 12:4]\nfour" in shown and "[Ayodhya 12:5]\nfive" in shown  # one heading, two ids


def test_numbered_passages_count_from_one():  # short labels for the writing step
    shown = format_evidence([make_hit(text="four"), make_hit(start=5, end=5, text="five")], numbered=True)  # two passages
    assert "[1]\nfour" in shown and "[2]\nfive" in shown and "12:4" not in shown  # numbers instead of places


def test_printed_lines_are_joined():  # line breaks of the page cost reading time
    shown = format_evidence([make_hit(text="Rama went to\nthe for-\nest.")])  # broken over three lines
    assert shown.endswith("Rama went to the forest.")  # one line, whole words
