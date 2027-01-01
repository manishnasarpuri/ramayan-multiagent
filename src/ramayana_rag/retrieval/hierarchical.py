"""Hierarchical search: the right chapters first, then the right sections and facts inside them, then the paragraphs to read.

Used by the research agent. No language model takes part; a small model compares meanings and another one puts texts in order.
"""
import re  # splits a question into words
from dataclasses import dataclass, replace  # result of one search, and hits with a new score
from pathlib import Path  # location of saved vectors

import numpy as np  # compares thousands of vectors at once

from ramayana_rag.domain.models import Hit  # a piece of the book with its place
from ramayana_rag.domain.protocols import Embedder, KeywordIndex, ParentStore, Reranker  # what this class depends on
from ramayana_rag.indexing.note_store import NoteStore  # facts about every chapter
from ramayana_rag.indexing.misprints import corrected  # a name the scan got wrong
from ramayana_rag.indexing.vector_table import load_vectors  # vectors that are computed once
from ramayana_rag.retrieval.aliases import canonical_name, strip_diacritics, variants_of  # spellings of names

CHAPTERS_WEIGHED = 40  # chapters whose cards the reranker reads
SECTIONS_WEIGHED = 60  # sections inside these chapters that it reads
FACTS_WEIGHED = 40  # facts inside these chapters that it reads
PLACES_COUNTED = 15  # places of each ranking that earn points
DAMPING = 10  # makes first places count clearly more than later ones
WEIGHTS = {"meaning": 0.5, "card": 1.0, "sections": 1.0, "facts": 1.0}  # how much each level says about a chapter
NEIGHBOUR_SHARE = 0.2  # share of its points a chapter gives to the ones before and after it, because a scene often runs over several
NOTE_CHAPTERS = 6  # chapters whose facts are read for a quick answer
BEST_SECTIONS = 3  # sections compared with passages already read
SMALLEST_REST = 0.02  # share of the words below which looking for one more chapter is pointless


@dataclass(frozen=True)  # immutable result
class Look:  # what one search found
    """Chapters from best to worst, and the best sections and facts inside them."""

    chapters: list[str]  # names such as 'Ayodhya 12'
    sections: list[Hit]  # best first
    facts: list[tuple[str, tuple[int, ...]]]  # chapter and paragraphs of each fact, best first


def order_chapters(rankings: list[tuple[list[str], float]]) -> list[str]:  # pure function on chapter names
    """Merge several rankings of chapters into one; an earlier place earns more points."""
    points: dict[str, float] = {}  # points per chapter
    for ranking, weight in rankings:  # every level
        for position, place in enumerate(ranking[:PLACES_COUNTED]):  # best places first
            points[place] = points.get(place, 0.0) + weight / (DAMPING + position)  # earlier earns more
    return sorted(points, key=lambda place: -points[place])  # most points first


def by_scene(order: list[str], known: set[str]) -> list[str]:  # pure function on chapter names
    """Return the chapters again, with neighbours of good ones moved up or added; known holds every chapter that exists."""
    points = {place: 1 / (DAMPING + position) for position, place in enumerate(order[:CHAPTERS_WEIGHED])}  # by their place
    shared = dict(points)  # with what the neighbours give
    for place, value in points.items():  # every good chapter
        kanda, sarga = place.rsplit(" ", 1)  # its place in the book
        for neighbour in (f"{kanda} {int(sarga) - 1}", f"{kanda} {int(sarga) + 1}"):  # before and after
            if neighbour in known:  # it exists
                shared[neighbour] = shared.get(neighbour, 0.0) + NEIGHBOUR_SHARE * value  # a share for the same scene
    return sorted(shared, key=lambda place: -shared[place])  # most points first


def in_turn(orders: list[list[str]]) -> list[str]:  # fair to every search
    """Return the chapters of all rankings, taking turns between them, without repeats."""
    return list(dict.fromkeys(order[rank] for rank in range(max(map(len, orders), default=0)) for order in orders if rank < len(order)))  # first places first


class HierarchicalSearch:  # one job: from a question to the paragraphs that should be read
    """Knows the book on three levels: chapters, sections with facts, and paragraphs."""

    def __init__(self, embedder: Embedder, reranker: Reranker, keywords: KeywordIndex, sections: tuple[list[Hit], np.ndarray], parents: ParentStore,  # models and stores
                 titles: dict[str, str], notes: NoteStore, cache: Path, words: int, chapter_words: int) -> None:  # all injected
        """Load the vectors of every level; those of chapters and facts are computed the first time."""
        self._embedder, self._reranker, self._keywords = embedder, reranker, keywords  # used for every search
        self._sections, self._section_vectors = sections  # pieces of about 200 words
        self._parents, self._titles, self._notes = parents, titles, notes  # text, titles and facts
        self._words, self._chapter_words = words, chapter_words  # most words in all, and from one chapter
        self._places = list(titles)  # every chapter, in the order of the book
        self._cards = {place: self._card(place) for place in self._places}  # what a chapter is about
        self._chapter_vectors = load_vectors(list(self._cards.values()), embedder, Path(cache) / "chapters.npz")  # upper level
        self._facts = [(place, note) for place in self._places for note in notes.get(place)]  # lower level, beside the sections
        self._fact_vectors = load_vectors([f"{titles[place]}. {note.text}" for place, note in self._facts], embedder, Path(cache) / "facts.npz") if self._facts else np.zeros((0, self._chapter_vectors.shape[1]), "float32")  # with the title, which says what it is about

    def _card(self, place: str) -> str:  # text of the upper level
        """Return the book, the title and all facts of a chapter in one text."""
        return f"{place.rsplit(' ', 1)[0]} Kanda: {self._titles[place]}. {' '.join(note.text for note in self._notes.get(place))}".strip()  # the whole chapter in about 170 words

    def look(self, query: str, kanda: str | None = None) -> Look:  # one search, from the top down
        """Find the best chapters for a query, then the best sections and facts inside them, which may still change the order of the chapters."""
        question = self._book_spelling(query)  # names as the book writes them
        vector = np.array(self._embedder.embed_query(question), dtype="float32")  # the question as numbers
        allowed = np.array([kanda is None or place.startswith(f"{kanda} ") for place in self._places])  # the chosen book only
        if not allowed.any():  # no such book
            return Look([], [], [])  # nothing found
        near_chapters = self._best(np.where(allowed, self._chapter_vectors @ vector, -np.inf))  # upper level
        near_sections = self._best(np.array([-np.inf if kanda not in (None, hit.kanda) else 0.0 for hit in self._sections]) + self._section_vectors @ vector) if self._sections else []  # lower level
        near_facts = self._best(np.array([-np.inf if kanda is not None and not place.startswith(f"{kanda} ") else 0.0 for place, _ in self._facts]) + self._fact_vectors @ vector) if self._facts else []  # lower level
        by_word = self._keywords.search(self._expand_names(query), SECTIONS_WEIGHED, kanda)  # names and rare words
        by_meaning = [self._places[i] for i in near_chapters]  # chapters by their cards
        pool = in_turn([by_meaning[:CHAPTERS_WEIGHED], self._unique(self._place(self._sections[i]) for i in near_sections[:100]), self._unique(self._facts[i][0] for i in near_facts[:100]), self._unique(map(self._place, by_word))])[:CHAPTERS_WEIGHED]  # chapters worth a closer look
        by_card = [place for _, place in self._sorted(self._reranker.score(question, [self._cards[place] for place in pool]), pool)]  # second opinion on whole chapters
        inside = set(pool)  # the search goes down only here
        found = [self._sections[i] for i in near_sections if self._place(self._sections[i]) in inside][:SECTIONS_WEIGHED * 2 // 3]  # by meaning
        held = {hit.chunk_id for hit in found}  # each only once
        found += [hit for hit in by_word if self._place(hit) in inside and hit.chunk_id not in held][:SECTIONS_WEIGHED - len(found)]  # and by words
        sections = [replace(hit, score=score) for score, hit in self._sorted(self._reranker.score(question, [hit.search_text for hit in found]), found)]  # best first
        told = [self._facts[i] for i in near_facts if self._facts[i][0] in inside][:FACTS_WEIGHED]  # facts of these chapters
        facts = [(place, note.paragraphs) for _, (place, note) in self._sorted(self._reranker.score(question, [note.text for _, note in told]), told)]  # best first
        order = order_chapters([(by_meaning, WEIGHTS["meaning"]), (by_card, WEIGHTS["card"]), (self._unique(map(self._place, sections)), WEIGHTS["sections"]), (self._unique(place for place, _ in facts), WEIGHTS["facts"])])  # every level has a say
        return Look(by_scene(order, set(self._places)), sections, facts)  # neighbours belong to the same scene

    def collect(self, looks: list[Look]) -> list[Hit]:  # fills the prompt
        """Return the paragraphs to read: chapters in turn from every search, up to the word limit, each in reading order."""
        found: list[Hit] = []  # paragraphs taken
        left = self._words  # words that still fit
        for place in in_turn([look.chapters for look in looks]):  # best chapter of every search first
            chosen = self.paragraphs(place, looks)  # the best part of a long chapter
            cost = sum(len(hit.text.split()) for hit in chosen)  # words it needs
            if cost <= left:  # it fits
                found += chosen  # read it
                left -= cost  # use them up
            if left < SMALLEST_REST * self._words:  # nearly full
                break  # enough
        return found  # best chapter first

    def paragraphs(self, place: str, looks: list[Look]) -> list[Hit]:  # lowest level
        """Return the whole chapter when it is short, otherwise the paragraphs behind its best facts and sections, up to the limit for one chapter."""
        text = self._parents.get(place)  # full chapter
        if text is None:  # not stored
            return []  # nothing to read
        parts = text.split("\n\n")  # numbered from 1
        kanda, sarga = place.rsplit(" ", 1)  # its location
        own = [hit for look in looks for hit in look.sections if self._place(hit) == place]  # sections found in it
        told = [number for look in looks for where, numbers in look.facts if where == place for number in numbers]  # paragraphs behind facts
        wanted = [] if len(text.split()) <= self._chapter_words else [*told, *(number for hit in own for number in range(hit.para_start, hit.para_end + 1))]  # a short chapter is read in full
        taken, used = [], 0  # paragraphs and their words
        for number in dict.fromkeys([*wanted, *range(1, len(parts) + 1)]):  # then the rest in reading order
            if 1 <= number <= len(parts) and used + len(parts[number - 1].split()) <= self._chapter_words:  # it exists and fits
                taken.append(number)  # take it
                used += len(parts[number - 1].split())  # count it
        score = max((hit.score for hit in own), default=0.0)  # confidence of the search
        return [Hit(f"{place}:{n}", kanda, int(sarga), n, n, parts[n - 1], score, corrected(self._titles.get(place, ""))) for n in sorted(taken)]  # citable one by one

    def collect_notes(self, looks: list[Look]) -> tuple[list[Hit], list[Hit]]:  # for a quick answer
        """Return the facts of the best chapters, and the paragraphs these facts stand for."""
        notes, book = [], {}  # facts to read, and the text they come from
        for place in in_turn([look.chapters for look in looks])[:NOTE_CHAPTERS]:  # best chapter first
            text = (self._parents.get(place) or "").split("\n\n")  # its paragraphs
            kanda, sarga = place.rsplit(" ", 1)  # its location
            for number, note in enumerate(self._notes.get(place), 1):  # each fact
                cites = tuple(n for n in note.paragraphs if n <= len(text))  # paragraphs that exist
                if cites:  # a fact without a source is not used
                    notes.append(Hit(f"{place}:note {number}", kanda, int(sarga), cites[0], cites[0], corrected(note.text), 0.0, corrected(self._titles.get(place, "")), cites))  # shown to the model
                    book.update((f"{place}:{n}", Hit(f"{place}:{n}", kanda, int(sarga), n, n, text[n - 1], 0.0, corrected(self._titles.get(place, "")))) for n in cites)  # used for checking
        return notes, list(book.values())  # each paragraph once

    def covers(self, question: str, evidence: list[Hit], kanda: str | None = None) -> bool:  # is a new search needed
        """Return True when the evidence holds the best section for the question and most of the next two."""
        best = self.look(question, kanda).sections[:BEST_SECTIONS]  # what a new search would put first
        held = {hit.chunk_id for hit in evidence}  # paragraphs already read
        inside = [all(f"{self._place(hit)}:{n}" in held for n in range(hit.para_start, hit.para_end + 1)) for hit in best]  # one verdict per section
        return bool(inside) and inside[0] and sum(inside) * 2 > len(inside)  # the best one, and the majority

    def name(self, place: str) -> str:  # for people
        """Return a chapter with its title."""
        title = " ".join(corrected(self._titles.get(place, "")).split())  # on one line
        return f"{place} ({title})" if title else place  # some have none

    def size(self, place: str) -> int:  # for the report
        """Return the number of paragraphs of a chapter."""
        return len((self._parents.get(place) or "").split("\n\n"))  # as numbered in the citations

    @staticmethod  # needs no instance state
    def _place(hit: Hit) -> str:  # chapter of a section
        """Return the chapter name of a hit."""
        return f"{hit.kanda} {hit.sarga}"  # such as 'Ayodhya 12'

    @staticmethod  # needs no instance state
    def _unique(items) -> list:  # keeps the order
        """Return the items without repeats."""
        return list(dict.fromkeys(items))  # first one stays

    @staticmethod  # needs no instance state
    def _best(closeness: np.ndarray) -> list[int]:  # from numbers to an order
        """Return the positions from closest to farthest, without those that are not allowed."""
        return [int(i) for i in np.argsort(-closeness, kind="stable") if closeness[i] > -np.inf]  # closest first

    @staticmethod  # needs no instance state
    def _sorted(scores: list[float], items: list) -> list[tuple]:  # from scores to an order
        """Return pairs of score and item, highest score first."""
        return sorted(zip(scores, items), key=lambda pair: -pair[0])  # equal scores keep their order

    @staticmethod  # needs no instance state
    def _book_spelling(query: str) -> str:  # for the models that read whole sentences
        """Return the query with every known name variant replaced by the book's spelling."""
        def spell(match: re.Match) -> str:  # handles one word
            """Return the book's spelling, or the word itself when it is not a known variant."""
            word = match.group(0)  # the word as typed
            canon = canonical_name(word)  # the book's form
            return word if canon == strip_diacritics(word) else canon.capitalize()  # change real variants only
        return re.sub(r"\w+", spell, query)  # apply to every word

    @staticmethod  # needs no instance state
    def _expand_names(query: str) -> str:  # for the search by words
        """Return the query plus every other spelling of the names in it."""
        extras = [spelling for word in re.findall(r"\w+", query) for spelling in variants_of(canonical_name(word)) if spelling != word]  # all known spellings
        return " ".join([query, *dict.fromkeys(extras)])  # original wording first
