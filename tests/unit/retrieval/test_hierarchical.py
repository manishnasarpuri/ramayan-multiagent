"""The search from chapters down to paragraphs, on a tiny book."""
from ramayana_rag.retrieval.hierarchical import Look, by_scene, in_turn, order_chapters  # pure functions
from tests.unit.small_book import search  # the unit under test over three chapters


def test_the_right_chapter_comes_first_and_is_read_in_order(tmp_path):  # the usual case
    finder, _ = search(tmp_path)  # everything fits
    look = finder.look("Who sends the storm?")  # one search
    assert look.chapters[0] == "Bala 2" and look.sections[0].chunk_id == "Bala 2:2-2" and look.facts[0] == ("Bala 2", (2, 3))  # all three levels agree
    assert [hit.chunk_id for hit in finder.collect([look])][:3] == ["Bala 2:1", "Bala 2:2", "Bala 2:3"]  # the whole short chapter, in order


def test_a_book_filter_is_kept_on_every_level(tmp_path):  # the sidebar
    look = search(tmp_path)[0].look("storm boat feast", "Yuddha")  # the best words are in another book
    assert look.chapters == ["Yuddha 1"] and {hit.kanda for hit in look.sections} == {"Yuddha"} and {place for place, _ in look.facts} == {"Yuddha 1"}  # nothing else
    assert search(tmp_path)[0].look("storm", "Nowhere").chapters == []  # an unknown book finds nothing


def test_a_long_chapter_gives_the_paragraphs_behind_its_facts(tmp_path):  # the limit for one chapter
    finder, _ = search(tmp_path, chapter_words=7)  # Bala 2 has twelve words
    assert [hit.chunk_id for hit in finder.paragraphs("Bala 2", [finder.look("Varuna sends a storm that sinks the boat")])] == ["Bala 2:2", "Bala 2:3"]  # the first paragraph has no room
    assert finder.paragraphs("Bala 99", []) == []  # no such chapter


def test_the_limit_for_all_chapters_is_kept(tmp_path):  # the size of the prompt
    finder, _ = search(tmp_path, words=12)  # room for one chapter
    assert {hit.sarga for hit in finder.collect([finder.look("Who sends the storm?")])} == {2}  # only the best one


def test_every_search_gets_its_best_chapter(tmp_path):  # two-sided questions
    finder, _ = search(tmp_path, words=25)  # room for two chapters
    read = finder.collect([Look(["Bala 2", "Bala 1"], [], []), Look(["Yuddha 1"], [], [])])  # two sides
    assert {f"{hit.kanda} {hit.sarga}" for hit in read} == {"Bala 2", "Yuddha 1"}  # one for each


def test_quick_answers_get_facts_and_their_paragraphs(tmp_path):  # facts are read, the book is checked
    finder, _ = search(tmp_path)  # small book
    notes, book = finder.collect_notes([finder.look("Who sends the storm?")])  # both lists
    assert notes[0].cites == (2, 3) and notes[0].text.startswith("Varuna sends") and "Bala 2:3" in {hit.chunk_id for hit in book}  # fact and text


def test_covers_compares_with_what_is_already_read(tmp_path):  # follow-up questions
    finder, _ = search(tmp_path)  # small book
    read = finder.collect([finder.look("Who sends the storm?")])  # everything
    assert finder.covers("Who sends the storm?", read) and not finder.covers("Who sends the storm?", [])  # enough, and nothing


def test_vectors_are_computed_once(tmp_path, monkeypatch):  # a second start is quick
    search(tmp_path)  # first start
    from tests.unit import small_book  # its embedder
    calls = []  # filled below
    real = small_book.WordEmbedder.embed  # as it was
    monkeypatch.setattr(small_book.WordEmbedder, "embed", lambda self, texts: calls.append(len(texts)) or real(self, texts))  # count
    search(tmp_path)  # second start
    assert calls == [7]  # only the seven sections that the test itself needs


def test_rankings_are_merged_and_take_turns():  # pure functions
    assert order_chapters([(["a", "b"], 1.0), (["b", "a"], 0.5)]) == ["a", "b"]  # the heavier one decides
    assert in_turn([["a", "b"], ["c"], []]) == ["a", "c", "b"] and in_turn([]) == []  # first places first


def test_a_chapter_between_two_good_ones_moves_up():  # a scene runs over several chapters
    known = {f"Bala {n}" for n in range(1, 10)}  # nine chapters
    order = by_scene(["Bala 2", "Bala 4", "Bala 8"], known)  # the third is missing
    assert order[:2] == ["Bala 2", "Bala 4"] and "Bala 3" in order and order.index("Bala 3") < order.index("Bala 1")  # added, before those with one good neighbour
    assert by_scene(["Bala 9"], known) == ["Bala 9", "Bala 8"]  # there is no tenth
