"""Tests for the citation helpers."""
from ramayana_rag.reasoning.citations import drop_unknown, drop_unquoted, extract_citations, find_unquoted  # functions under test
from tests.unit.reasoning.fakes import make_hit  # hit builder


def test_extract_citations_parses_tags():  # tags are returned in order without brackets
    assert extract_citations("A [Ayodhya 12:4] and B [Bala 1:2].") == ["Ayodhya 12:4", "Bala 1:2"]  # two tags


def test_unknown_citation_is_removed():  # review focus 1: nothing invented survives
    checked = drop_unknown("Real [Ayodhya 12:4] fake [Lanka 99:9].", {"Ayodhya 12:4"})  # one unknown
    assert "Lanka 99:9" not in checked.text and "Ayodhya 12:4" in checked.text  # fake gone, real kept
    assert checked.removed == ["Lanka 99:9"]  # removal is reported
    assert drop_unknown("No tags.", set()).removed == []  # nothing to remove


def test_quoted_phrase_not_in_paragraph_is_flagged():  # invented quotes are caught
    hit = make_hit(text="Rama said, go to the forest with me.")  # evidence text
    good = 'He said "go to the forest" [Ayodhya 12:4].'  # genuine quote
    bad = 'He said "return to the palace" [Ayodhya 12:4].'  # invented quote
    assert find_unquoted(good, [hit]) == []  # genuine passes
    assert find_unquoted(bad, [hit]) == ["return to the palace"]  # invented flagged


def test_correct_quote_with_curly_quotes_and_spacing_survives():  # quote matching is forgiving about typography
    hit = make_hit(text="Rama said,\n  “Go  to the Forest, with me!” and left.")  # evidence with curly quotes and line breaks
    text, dropped = drop_unquoted('He said “go to the forest with me” [Ayodhya 12:4]. Rama left.', [hit])  # curly quotes in the answer
    assert "[Ayodhya 12:4]" in text and dropped == []  # citation kept, nothing dropped


def test_tag_after_sentence_period_stays_with_its_sentence():  # a tag placed after the full stop belongs to the sentence before it
    hit = make_hit(text="Rama said, go to the forest with me.")  # evidence text
    text, dropped = drop_unquoted('He said "return to the palace". [Ayodhya 12:4] He left.', [hit])  # wrong quote, tag after the period
    assert "return to the palace" not in text and dropped == ["return to the palace"]  # unsupported sentence is still dropped


def test_quote_with_ellipsis_and_diacritics_survives():  # elided quotes are checked piece by piece
    hit = make_hit(text="Rāma, the son of Dasharatha, went into the great forest.")  # evidence with a diacritic
    text, dropped = drop_unquoted('He was "Rama, the son ... went into the great forest" [Ayodhya 12:4].', [hit])  # elided quote without the diacritic
    assert "[Ayodhya 12:4]" in text and dropped == []  # kept


def test_quote_from_another_paragraph_corrects_the_citation():  # the quote is real but the tag is wrong
    cited = make_hit(start=4, end=4, text="Rama went to the forest.")  # cited paragraph
    other = make_hit(start=9, end=9, text="Sita spoke of the golden deer.")  # uncited paragraph
    text, dropped = drop_unquoted('She spoke of "the golden deer" [Ayodhya 12:4].', [cited, other])  # quote lives elsewhere
    assert text == 'She spoke of "the golden deer" [Ayodhya 12:9].' and dropped == []  # kept, citing the right paragraph


def test_wrong_fragment_of_an_elided_quote_is_dropped():  # every piece of an elided quote must be in the evidence
    hit = make_hit(text="Rama, the son of Dasharatha, went into the great forest.")  # evidence text
    text, dropped = drop_unquoted('He was "Rama, the son ... returned to the palace" [Ayodhya 12:4].', [hit])  # second piece is invented
    assert text == "" and dropped  # the sentence is dropped and reported


def test_near_quote_loses_its_marks_but_stays():  # a word or two differs from the book
    hit = make_hit(text="Cherish thy mother Kaikeyi and be not wroth with her.")  # evidence text
    text, dropped = drop_unquoted('He said "cherish thy mother Kaikeyi and never be wroth" [Ayodhya 12:4].', [hit])  # reworded slightly
    assert text == "He said cherish thy mother Kaikeyi and never be wroth [Ayodhya 12:4]." and dropped == []  # not shown as word for word


def test_single_word_in_quotation_marks_is_not_evidence():  # marks used for emphasis
    text, dropped = drop_unquoted('He was "resolute" [Ayodhya 12:4].', [make_hit()])  # word not in the text
    assert text == "He was resolute [Ayodhya 12:4]." and dropped == []  # only the marks go


def test_added_citation_stays_inside_its_sentence():  # not after the full stop, where it seems to open the next sentence
    hits = [make_hit(start=n, end=n, text=t) for n, t in ((4, "Rama went."), (5, "Sita went."), (9, "The deer shone like gold."))]  # three paragraphs
    text, _ = drop_unquoted('They saw "the deer shone like gold" [Ayodhya 12:4][Ayodhya 12:5]. They left.', hits)  # quote is in a third paragraph
    assert text == 'They saw "the deer shone like gold" [Ayodhya 12:4][Ayodhya 12:5][Ayodhya 12:9]. They left.'  # added before the full stop


def test_list_items_keep_their_lines_and_are_numbered_again():  # answers are lists of key points
    text = '1. Rama left [Ayodhya 12:4].\n2. He said "fly to the moon and never return" [Ayodhya 12:4].\n\n3. He "went to the forest" [Ayodhya 12:4].'  # the second is invented
    kept, dropped = drop_unquoted(text, [make_hit()])  # hit text is "Rama went to the forest."
    assert kept == '1. Rama left [Ayodhya 12:4].\n2. He "went to the forest" [Ayodhya 12:4].'  # one item gone, no gap in the numbers
    assert dropped == ["fly to the moon and never return"]  # and reported


def test_a_right_source_stays_when_another_quotation_needs_a_second_one():  # one source, two quotations
    hits = [make_hit(text="I am fully satisfied."), make_hit(text="She was filled with wonder and delight.", start=5, end=5)]  # each paragraph holds one of them
    text, dropped = drop_unquoted('She was "filled with wonder and delight" and "fully satisfied" [Ayodhya 12:4].', hits)  # the source fits the second quotation only
    assert text == 'She was "filled with wonder and delight" and "fully satisfied" [Ayodhya 12:4][Ayodhya 12:5].'  # nothing right is lost
    assert dropped == []  # both are in the book


def test_a_right_source_stays_beside_a_near_quotation():  # a word or two differs from the book
    hits = [make_hit(text="Cherish thy mother Kaikeyi, never be wroth."), make_hit(text="The golden deer shone.", start=5, end=5)]  # the first is only nearly quoted
    text, _ = drop_unquoted('He said "cherish thy mother Kaikeyi and never be wroth" of "the golden deer" [Ayodhya 12:4].', hits)  # the source fits the near quotation
    assert text == 'He said cherish thy mother Kaikeyi and never be wroth of "the golden deer" [Ayodhya 12:4][Ayodhya 12:5].'  # both sources


def test_a_word_from_another_chapter_brings_no_source():  # the same word may describe somebody else there
    hits = [make_hit(text="I am fully satisfied."), make_hit(text="The king was overjoyed.", sarga=14, start=19, end=19)]  # the king, not the queen
    text, dropped = drop_unquoted('Kaikeyi was "overjoyed" and "fully satisfied" [Ayodhya 12:4].', hits)  # one word is not in the source
    assert text == 'Kaikeyi was overjoyed and "fully satisfied" [Ayodhya 12:4].'  # no longer shown as a quotation, and no foreign source
    assert dropped == []  # the sentence stands


def test_a_word_from_the_same_chapter_corrects_the_source():  # the writer was one paragraph off
    hits = [make_hit(text="He rose."), make_hit(text="These were outrageous utterances.", start=5, end=5)]  # the next paragraph
    text, _ = drop_unquoted('He could not bear the "outrageous utterances" [Ayodhya 12:4].', hits)  # wrong number, right chapter
    assert text == 'He could not bear the "outrageous utterances" [Ayodhya 12:5].'  # corrected as before
