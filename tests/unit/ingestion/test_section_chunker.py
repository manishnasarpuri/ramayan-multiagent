"""Tests for the section chunker, using invented text."""
from ramayana_rag.domain.models import Passage  # input record
from ramayana_rag.ingestion.section_chunker import SectionChunker  # class under test


def chapter(sarga, count, words=10):  # builds one chapter
    """Return count paragraphs of the given length."""
    return [Passage("Bala", sarga, n, f"p{n} " + "word " * (words - 1), "The Bow") for n in range(1, count + 1)]  # titled paragraphs


def test_sections_overlap_and_cover_everything():  # no paragraph is lost
    chunks = SectionChunker(30, 20).split(chapter(1, 7))  # three paragraphs a section, starting every two
    assert [(c.para_start, c.para_end) for c in chunks] == [(1, 3), (3, 5), (5, 7)]  # overlapping by one, ending with the chapter
    assert chunks[0].chunk_id == "Bala 1:1-3" and chunks[0].text.count("\n\n") == 2  # paragraphs stay separable


def test_sections_never_cross_chapters():  # each chapter on its own
    chunks = SectionChunker(100, 50).split(chapter(1, 2) + chapter(2, 1))  # two short chapters
    assert [c.chunk_id for c in chunks] == ["Bala 1:1-2", "Bala 2:1-1"]  # one section each


def test_long_paragraph_does_not_loop_or_get_lost():  # one paragraph longer than a section
    chunks = SectionChunker(30, 20).split(chapter(1, 3, words=80))  # each paragraph exceeds the size
    assert [c.para_start for c in chunks] == [1, 2, 3]  # each stands alone


def test_title_heads_the_searchable_text_only():  # indexes see the title, the answerer reads the clean text
    chunk = SectionChunker(30, 20).split(chapter(4, 1))[0]  # one section
    assert chunk.search_text.startswith("Bala Kanda, chapter 4: The Bow. p1") and "The Bow" not in chunk.text  # heading is separate
