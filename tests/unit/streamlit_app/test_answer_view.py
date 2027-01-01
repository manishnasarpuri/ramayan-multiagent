"""How an answer is taken apart and what is offered below it."""
from ramayana_rag.streamlit_app import answer_view, look, story  # units under test


def test_points_and_sources_are_taken_apart():  # the usual shape
    text = "1. He left [Bala 1:2][Bala 1:3-4].\n* She wept [Bala 1:5], then slept."  # as the engine writes it
    assert answer_view.take_apart(text) == [("He left.", ["Bala 1:2", "Bala 1:3-4"]), ("She wept, then slept.", ["Bala 1:5"])]  # nothing lost


def test_filler_is_left_out_but_remarks_stay():  # lines without a source
    points = answer_view.take_apart("The points are:\n1. He left [Bala 1:2].\nNothing more is said.")  # both kinds
    assert [words for words, _ in points] == ["He left.", "Nothing more is said."]  # only the empty phrase is gone


def test_draft_is_safe_and_shows_what_is_there():  # while writing
    assert "&lt;b&gt;" in answer_view.draft("1. <b>He</b> left") and "Still writing" in answer_view.draft("")  # no foreign HTML, never empty


def test_place_is_marked_only_when_most_sources_happen_there():  # no guesses
    lanka = [place.name for place in story.PLACES].index("Lanka")  # its position
    assert answer_view.place_of(["Yuddha 110:5", "Yuddha 104:7", "Bala 18:6"]) == lanka  # two of three
    assert answer_view.place_of(["Yuddha 110:5", "Bala 18:6"]) is None and answer_view.place_of(["Bala 30:1"]) is None and answer_view.place_of([]) is None  # half, a journey, nothing


def test_known_scenes_are_at_the_right_place():  # agrees with the walk, whose steps were checked against the book
    assert all(story.where(stop.source) == stop.place for stop in story.WALK)  # every step


def test_scene_ranges_do_not_overlap():  # one place per chapter
    for ranges in story.SCENES.values():  # every book
        assert all(first <= last and last < following for (first, last, _), (following, _, _) in zip(ranges, ranges[1:]))  # in order


def test_people_and_questions():  # below the answer
    people = answer_view.people_in("Sita saw Hanuman. Sita wept.")  # two people
    assert [person.name for person in people] == ["Sita", "Hanuman"]  # most often named first
    offered = answer_view.next_questions(None, people, set())  # nothing asked yet
    assert len(offered) == answer_view.MOST_NEXT and offered[0] in people[0].questions and offered[1] in people[1].questions  # taking turns
    assert offered[0] not in answer_view.next_questions(None, people, {answer_view.plain(offered[0])})  # asked before


def test_scene_without_a_place_is_only_the_picture():  # no empty label
    assert look.scene("Bala", None, "") == look.strip("Bala")  # as before


def test_sources_of_one_chapter_share_a_link():  # they took more room than the answer
    assert answer_view.by_chapter(["Aranya 42:13", "Yuddha 128:6-8", "Aranya 42:11"]) == {"Aranya 42:11, 13": ["Aranya 42:11", "Aranya 42:13"], "Yuddha 128:6-8": ["Yuddha 128:6-8"]}  # in the order of the book


def test_links_pictures_and_html_of_the_model_do_not_work():  # a question may try to make it write them
    import re  # finds signs that still work
    for text in ("![x](https://evil.example/?q=1)", "[click](https://evil.example)", "<img src=x>"):  # three ways
        assert not re.search(r"(?<!\\)[\[\]<>]", answer_view.harmless(text)) and re.search(r"(?<!\\)[\[\]<>]", text)  # every sign is switched off, and the search would find one
