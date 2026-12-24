"""Corrects the names of the Ramayana in a spoken question, because speech recognition does not know most of them.

A word is changed only when the book never uses it and it sounds like a name of the book.
"""
import re  # finds words and rewrites sounds
from collections import Counter  # counts how words are written
from difflib import SequenceMatcher  # compares two spellings
from typing import Iterable  # texts of the book

FEWEST = 5  # times a name must occur in the book
CLOSE = 0.74  # likeness of sound from which a word is taken for one of the best-known names
CLOSER = 0.82  # the same for all other names, which are easily mixed up
COMMON = {"Rama", "Sita", "Lakshmana", "Hanuman", "Ravana", "Kaikeyi", "Dasaratha", "Bharata", "Sugriva", "Bali", "Jatayu", "Kumbhakarna", "Manthara", "Maricha", "Kaushalya", "Bibishana", "Indrajita"}  # asked about most, so a rougher likeness is enough
SMALL = {"and", "are", "about", "after", "at", "between", "by", "did", "do", "does", "for", "from", "how", "in", "is", "of", "on", "or", "that", "the", "to", "was", "were", "what", "when", "who", "why", "with"}  # never the first half of a name
_SOUNDS = [(r"[^a-z]", ""), (r"([bcdgjkpt])h", r"\1"), (r"sh|s", "s"), (r"ee|ie|ey|ei|ye|y", "i"), (r"oo|ou", "u"), (r"aa+", "a"), (r"w|v", "b"), (r"c|q", "k"), (r"z", "s"), (r"(.)\1+", r"\1"), (r"(?<=..)[aeh]$", "")]  # spellings that sound alike; a last a is often not heard
_WORD = re.compile(r"[A-Za-z]+(?:'s)?")  # a word, perhaps with a possessive ending


def sound(word: str) -> str:  # pure function
    """Return a rough spelling by sound, equal for Vibhishana and Vibishan."""
    text = word.lower()  # capitals are not heard
    for pattern, replacement in _SOUNDS:  # one kind after the other
        text = re.sub(pattern, replacement, text)  # simpler every time
    return text  # short


class NameFixer:  # one job: names in a heard sentence
    """Knows the words and names of the book."""

    def __init__(self, texts: Iterable[str], extra: Iterable[str] = ()) -> None:  # the book, and spellings used in questions
        """Collect every word, and every name with its sound."""
        words = Counter(word for text in texts for word in re.findall(r"[A-Za-z]+", text))  # as written
        self._plain = {word for word in words if word.islower()}  # ordinary words are never changed
        names = {word for word, times in words.items() if times >= FEWEST and len(word) > 3 and word[0].isupper() and word[1:].islower() and words[word.lower()] * 4 < times}  # nearly always with a capital letter
        self._names = {name: sound(name) for name in sorted(names | {word.capitalize() for word in extra})}  # each with its sound

    def fix(self, sentence: str) -> str:  # called with every spoken question
        """Return the sentence with nearly understood names in the book's or a common spelling."""
        found = list(_WORD.finditer(sentence))  # with their places
        result, end, skip = [], 0, False  # finished pieces, where they end, and whether a word was used up
        for number, match in enumerate(found):  # from the beginning
            if skip:  # it was the second half of a name
                skip = False  # go on after it
                continue  # nothing to do
            word, possessive = self._bare(match.group())  # without the ending
            following = found[number + 1] if number + 1 < len(found) else None  # the word after it
            last, name = match.end(), None  # what is replaced, and by what
            if number and following and sentence[match.end():following.start()] == " " and self._strange(word, self._bare(following.group())[0]):  # two halves of a name, perhaps
                name = self._closest(word + self._bare(following.group())[0])  # taken together
                if name:  # yes
                    last, possessive, skip = following.end(), self._bare(following.group())[1], True  # both are replaced
            if name is None and self._unknown(word):  # a single strange word
                name = self._closest(word)  # perhaps a name
            result += [sentence[end:match.start()], name + possessive if name else sentence[match.start():last]]  # what stood before, and the word
            end = last  # go on from here
        return "".join(result) + sentence[end:]  # with the rest

    @staticmethod  # needs no instance state
    def _bare(word: str) -> tuple[str, str]:  # takes the ending off
        """Return a word without its possessive ending, and the ending."""
        return (word[:-2], "'s") if word.endswith("'s") else (word, "")  # one of the two

    def _unknown(self, word: str) -> bool:  # may it be changed
        """Return True for a word that the book uses neither as a name nor otherwise."""
        return len(word) > 3 and word.capitalize() not in self._names and word.lower() not in self._plain  # short words say too little

    def _strange(self, first: str, second: str) -> bool:  # may two words be one name
        """Return True when the second word has a capital letter although it follows one, and neither is a name already."""
        return second[:1].isupper() and first.lower() not in SMALL and first.capitalize() not in self._names and second.capitalize() not in self._names and (first[:1].isupper() or second.lower() not in self._plain)  # as in "Kam Hakana" and "my Naka"

    def _closest(self, word: str) -> str | None:  # by sound, then by spelling
        """Return the name that sounds most like a word, or None when none is close enough."""
        heard = sound(word)  # rough spelling
        best = max(((SequenceMatcher(None, heard, own).ratio(), SequenceMatcher(None, word.lower(), name.lower()).ratio(), name) for name, own in self._names.items()), default=(0.0, 0.0, ""))  # of names that sound alike, the one spelled most like it
        known = any(sound(name) == self._names.get(best[2]) for name in COMMON)  # one of the best-known, in any spelling
        return best[2] if best[0] >= (CLOSE if known else CLOSER) else None  # only when it is close
