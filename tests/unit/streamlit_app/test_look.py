"""Checks the small pieces of HTML and text of the page."""
from datetime import date, timedelta  # days

from ramayana_rag.streamlit_app import look, story  # functions under test


def test_citations_become_labels_after_the_punctuation():  # the full stop belongs to the sentence
    assert look.with_badges("1. He left [Bala 1:2][Bala 1:3-4].").split() == "1. He left. :gray-badge[Bala 1:2] :gray-badge[Bala 1:3-4]".split()  # both kept, in order


def test_text_from_the_book_cannot_become_html():  # shown as written
    assert "<b>" not in look.passage("Bala 1:2", "<b>x</b>") and "<b>" not in look.waiting("<b>x</b>")  # escaped


def test_a_chapter_starts_at_the_cited_lines():  # the rest is folded away
    drawn = look.chapter(["one", "two", "three"], 2, 2)  # second paragraph cited
    assert drawn.index("<details>") < drawn.index("one") < drawn.index("</details>") < drawn.index("two") < drawn.index("three")  # order on the page
    assert drawn.count('class="cited"') == 1 and "<details>" not in look.chapter(["one"], 0, 0)  # one mark; nothing folded without a citation


def test_every_book_and_person_has_a_picture():  # a missing file would break the page
    for name in [*story.ABOUT, *(person.name for person in story.PEOPLE), *(riddle.name for riddle in story.RIDDLES), *(stop.picture for stop in story.WALK), *(stop.traveller for stop in story.WALK), *(f"leaf-{leaf.scene}" for leaf in story.LEAVES), "bridge", "map"]:  # all of them
        assert look.picture(name).startswith("data:image/svg+xml")  # found and readable
    assert set(look.SKIES) == set(look.SIDEBARS) == set(story.ABOUT)  # colours for every book


def test_the_leaf_changes_every_day_and_when_it_is_turned():  # and stays the same otherwise
    today = date(2026, 12, 23)  # any day
    assert story.leaf_for(today) == story.leaf_for(date(2026, 12, 23)) != story.leaf_for(today + timedelta(days=1))  # same, then another
    assert story.leaf_for(today, 1) == story.leaf_for(today + timedelta(days=1)) and story.leaf_for(today, len(story.LEAVES)) == story.leaf_for(today)  # turned once, and all the way round


def test_riddles_and_walk_are_complete():  # content that would only fail when it is reached
    assert all(len(riddle.clues) == 3 and riddle.name not in riddle.others and len(set(riddle.others)) == 3 for riddle in story.RIDDLES)  # three clues, four names
    assert all(0 <= stop.place < len(story.PLACES) for stop in story.WALK) and len(look.SPOTS) == len(story.PLACES)  # places on the map
