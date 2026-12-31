"""Knows which words are names in the book, so that a question may be typed in any letters.

Used before the search, by the coverage agent and for spoken questions. It uses no language model.
"""
import re  # splits texts into words
from collections import Counter  # counts how a word is written
from typing import Iterable  # type of the texts

FEWEST = 5  # a rarer word is not turned into a name, because it may be a scanning mistake
SHORTEST = 4  # letters; shorter words are too often something else
_ORDINARY = {"alas", "celestials", "creator", "grand", "grandsire", "havana", "immortals", "laksh", "marietta", "meantime", "meanwhile", "mount", "preserver", "thereat", "thereupon", "today", "twice", "vish"}  # written with a capital letter in the book, but no names, or misread ones
_WORD = re.compile(r"[A-Za-z]+")  # a word without accents


def mostly_capital(words: Counter, fewest: int) -> set[str]:  # pure function
    """Return the words that nearly always begin with a capital letter, from a count of all words as they are written."""
    return {word for word, times in words.items() if times >= fewest and len(word) >= SHORTEST and word[0].isupper() and word[1:].islower() and words[word.lower()] * 4 < times}  # hardly ever small


class BookNames:  # one job: telling names from other words
    """Collects the names of the book once, when the engine starts."""

    def __init__(self, texts: Iterable[str], extra: Iterable[str] = ()) -> None:  # the book, and spellings used in questions
        """Count every word and keep the names in small letters."""
        words = Counter(word for text in texts for word in _WORD.findall(text))  # as written
        more = {word.lower() for word in extra} - _ORDINARY  # such as "vibhishana", which the book spells differently
        self.names = {word.lower() for word in mostly_capital(words, 1)} - _ORDINARY | more  # rare ones too
        self._certain = {word.lower() for word in mostly_capital(words, FEWEST)} - _ORDINARY | more  # these may be corrected

    def capitals(self, question: str) -> str:  # called with every question
        """Return the question with a capital letter at its beginning and at every name; other words stay as they are."""
        named = _WORD.sub(lambda match: match[0].capitalize() if match[0].lower() in self._certain else match[0], question)  # small or all capitals
        return named[:1].upper() + named[1:]  # the rules for two-sided questions expect it
