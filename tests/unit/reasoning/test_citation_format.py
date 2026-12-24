"""Tests for full-width citation brackets and the empty-answer refusal (invented data only)."""
from ramayana_rag.reasoning import citations  # module under test
from ramayana_rag.reasoning.citations import drop_unknown, extract_citations  # functions under test


def test_fullwidth_brackets_become_citations():  # the model sometimes writes full-width brackets
    """A citation written with full-width brackets is kept and then read as a citation."""
    checked = drop_unknown("A claim \u3010Bala 48:11\u3011.", {"Bala 48:11"})  # clean with a known id
    assert checked.removed == []  # the known citation is not dropped
    assert extract_citations(checked.text) == ["Bala 48:11"]  # and it is read as a citation


def test_unknown_fullwidth_citation_is_still_dropped():  # bad ids are still removed
    """A full-width citation to an unknown id is removed and reported."""
    checked = drop_unknown("A claim \u3010Bala 99:1\u3011.", {"Bala 48:11"})  # clean with other ids only
    assert checked.removed == ["Bala 99:1"]  # the unknown id is reported
    assert extract_citations(checked.text) == []  # and no citation remains


KNOWN = {"Yuddha 63:2", "Yuddha 63:3", "Yuddha 63:4", "Bala 48:10", "Bala 49:9"}  # places held by the evidence


def clean(text):  # shortcut for the function under test
    """Return the text after tags were put in plain form and checked."""
    return citations.drop_unknown(text, KNOWN)  # cleaned text and removed ids


def test_special_spaces_dashes_and_bold_are_read():  # forms real models write
    """A tag with a narrow space, a non-breaking hyphen or bold marks is still a citation."""
    assert clean("He spoke [Yuddha\u202f63:2\u20114].").text == "He spoke [Yuddha 63:2-4]."  # narrow space and special hyphen
    assert clean("**[Bala\u202f48:10]** Ahalya").text == "[Bala 48:10] Ahalya"  # bold outside the bracket
    assert clean("[**Bala 48:10**] Ahalya").text == "[Bala 48:10] Ahalya"  # bold inside the bracket


def test_lists_become_separate_tags():  # several places in one bracket
    """A list is split into one tag per place, and a left-out kanda is carried over."""
    assert clean("So [Bala 49:9, Bala 48:10].").text == "So [Bala 49:9][Bala 48:10]."  # both named
    assert clean("So [Yuddha 63:2; 63:4].").text == "So [Yuddha 63:2][Yuddha 63:4]."  # second one unnamed


def test_missing_kanda_is_filled_only_when_unambiguous():  # no guessing
    """A tag without a kanda is completed from the evidence, or left as it is."""
    assert clean("So [63:3].").text == "So [Yuddha 63:3]."  # only one kanda has it
    assert citations.extract_citations(clean("So [99:1].").text) == []  # unknown place is not a citation


def test_range_needs_both_ends_in_the_evidence():  # ranges are checked too
    """A range inside the evidence is kept and one that runs outside it is removed."""
    assert clean("A [Yuddha 63:2-3].").removed == []  # inside the evidence
    assert clean("A [Yuddha 63:2-9].").removed == ["Yuddha 63:2-9"]  # runs past it


def test_passage_numbers_become_places():  # the model cites by number
    """Single numbers, lists and ranges become full tags; numbers of no passage are left out."""
    from ramayana_rag.reasoning.citations import name_numbers  # function under test
    from tests.unit.reasoning.fakes import make_hit  # builds search results
    hits = [make_hit(start=n, end=n) for n in (4, 5, 6)]  # three passages
    assert name_numbers("He left [2].", hits) == "He left [Ayodhya 12:5]."  # one number
    assert name_numbers("So [1, 3] and [1\u20133].", hits) == "So [Ayodhya 12:4][Ayodhya 12:6] and [Ayodhya 12:4][Ayodhya 12:5][Ayodhya 12:6]."  # list and range
    assert name_numbers("So [Passage 1] and \u30103\u3011, not [9] or [0].", hits) == "So [Ayodhya 12:4] and [Ayodhya 12:6], not  or ."  # other forms and unknown numbers
    assert name_numbers("Kept [Ayodhya 12:4].", hits) == "Kept [Ayodhya 12:4]."  # a full tag is left alone
