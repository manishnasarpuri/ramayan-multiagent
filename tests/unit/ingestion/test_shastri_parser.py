"""Unit tests for the Shastri parser, using small invented samples."""
import pytest  # parametrised cases

from ramayana_rag.ingestion.shastri_parser import chapter_number, parse_shastri, split_paragraphs  # code under test


@pytest.mark.parametrize("token,expected", [  # each form paired with its number
    ("2", 2), ("10", 10), ("102", 102), ("I", 1), ("II", 11), ("III", 111),  # plain and roman-looking forms
    ("i6", 16), ("l8", 18), ("6o", 60), ("6i", 61), ("3 I", 31), ("I 00", 100),  # letters for digits, spaced forms
    ("lOI", 101), ("io6", 106), ("I 10", 110), ("X", 1), ("XO", 10), ("zi", 11),  # more OCR forms
])  # end of the table
def test_chapter_headings_with_ocr_noise_map_to_numbers(token, expected):  # numeral decoding
    assert chapter_number(token) == expected  # decoded value matches


def test_book_headings_map_to_kanda_names():  # each book heading form gives its name
    forms = ["BOOK I", "BOOK  II.", "BOOK III", "BOOK IV.", "BOOK V", "BOOK VI.", "BOOK VII"]  # invented heading spellings
    text = "\n".join(f"{f}\n\nCHAPTER 1\n\nText {n}.\n" for n, f in enumerate(forms))  # one chapter per book
    names = [p.kanda for p in parse_shastri(text)]  # kanda of each passage
    assert names == ["Bala", "Ayodhya", "Aranya", "Kishkindha", "Sundara", "Yuddha", "Uttara"]  # in book order


def test_chapters_restart_in_each_book():  # chapter numbers are per book
    text = "BOOK I\nCHAPTER 1\nA.\nCHAPTER 2\nB.\nBOOK II\nCHAPTER 1\nC.\n"  # two books
    keys = [(p.kanda, p.sarga) for p in parse_shastri(text)]  # location of each passage
    assert keys == [("Bala", 1), ("Bala", 2), ("Ayodhya", 1)]  # second book restarts at 1


def test_paragraphs_restart_each_chapter():  # numbering is per chapter
    text = "BOOK I\n\nCHAPTER 1\n\nOne a.\n\nOne b.\n\nCHAPTER 2\n\nTwo a.\n"  # two chapters
    keys = [(p.sarga, p.para) for p in parse_shastri(text)]  # chapter and paragraph
    assert keys == [(1, 1), (1, 2), (2, 1)]  # paragraph numbers restart


def test_text_before_first_book_is_ignored():  # preface lines yield no passages
    text = "Preface line.\n\nCHAPTER 9\n\nStray.\n\nBOOK I\n\nCHAPTER 1\n\nReal.\n"  # junk before the first book
    assert [p.text for p in parse_shastri(text)] == ["Real."]  # only the real chapter


def test_garbled_headings_follow_the_running_sequence():  # misread numerals are fixed by position
    text = "BOOK I\nCHAPTER 1\nA.\nCHAPTEK 2\nB.\nchapter 3\nC.\nCHAPTER 1.\nD.\n"  # garbled word, plain digit, wrong digit
    assert [p.sarga for p in parse_shastri(text)] == [1, 2, 3, 4]  # 1 in slot 4 is read as 4


def test_a_skipped_chapter_raises():  # a heading ahead of the sequence means a lost heading
    with pytest.raises(ValueError):  # expected failure
        parse_shastri("BOOK I\nCHAPTER 1\nA.\nCHAPTER 5\nB.\n")  # jumps from 1 to 5


def test_glossary_after_a_book_is_ignored_until_the_next_book():  # back matter is not story text
    text = "BOOK I\nCHAPTER 1\nA.\nGLOSSARY\nTerm. A word.\nBOOK II\nCHAPTER 1\nB.\n"  # glossary between books
    assert [(p.kanda, p.text) for p in parse_shastri(text)] == [("Bala", "A."), ("Ayodhya", "B.")]  # glossary dropped


def test_summary_style_book_lines_are_not_headings():  # a book line with prose after it is not a heading
    text = "Book  II.  (Name.)  King goes forth to the wood,\nBOOK I\nCHAPTER 1\nA.\n"  # invented summary line first
    assert [p.kanda for p in parse_shastri(text)] == ["Bala"]  # only the real heading counts


def test_summary_line_after_chapter_heading_is_dropped():  # the one-line chapter summary is not a paragraph
    text = "BOOK I\n\nCHAPTER 1\n\nA traveller reaches the old town\n\nFirst real paragraph.\n\nSecond real paragraph.\n"  # invented sample
    paras = [p.text for p in parse_shastri(text)]  # paragraph texts
    assert paras == ["First real paragraph.", "Second real paragraph."]  # summary gone, others kept


def test_two_line_summary_is_dropped_and_numbering_starts_at_one():  # wrapped summaries go too
    text = "BOOK I\n\nCHAPTER 1\n\nA traveller reaches the old town\nand meets the elder\n\nBody one.\n"  # invented sample
    result = parse_shastri(text)  # parsed passages
    assert [(p.para, p.text) for p in result] == [(1, "Body one.")]  # only the body, numbered from 1


def test_first_paragraph_with_final_punctuation_is_kept():  # a real sentence is not a summary
    text = "BOOK I\n\nCHAPTER 1\n\nShort but complete.\n\nNext paragraph.\n"  # invented sample
    assert [p.text for p in parse_shastri(text)] == ["Short but complete.", "Next paragraph."]  # nothing dropped


def test_summary_line_merged_into_first_paragraph_is_dropped():  # no blank line between summary and story
    text = "BOOK I\n\nCHAPTER 1\n\nA Small Invented Title\nThe traveller walked on through the quiet town,\nand rested by the well.\n\nSecond paragraph.\n"  # invented sample
    paras = [p.text for p in parse_shastri(text)]  # paragraph texts
    assert paras == ["The traveller walked on through the quiet town,\nand rested by the well.", "Second paragraph."]  # title line removed, story kept


def test_short_first_line_ending_with_full_stop_is_kept():  # a real short sentence is never a summary
    text = "BOOK I\n\nCHAPTER 1\n\nHe left.\nThe road was long and the night was cold for him.\n\nNext.\n"  # invented sample
    assert [p.text for p in parse_shastri(text)][0] == "He left.\nThe road was long and the night was cold for him."  # nothing dropped


def test_normal_chapter_keeps_wrapped_paragraph_lines():  # long wrapped lines are story text
    text = "BOOK I\n\nCHAPTER 1\n\nThe traveller walked on through the quiet town and then\nrested by the old well in the square.\n\nSecond paragraph.\n"  # invented sample
    assert [p.text for p in parse_shastri(text)][0].startswith("The traveller walked")  # first line kept


def test_paragraphs_are_blocks_between_blank_lines():  # the splitter every chapter goes through
    """Blank lines separate paragraphs; indentation is dropped and line breaks inside a paragraph stay."""
    assert split_paragraphs(["", "  Rama spoke", "to Sita.", "", " ", "She answered."]) == ["Rama spoke\nto Sita.", "She answered."]  # two blocks, nothing empty
