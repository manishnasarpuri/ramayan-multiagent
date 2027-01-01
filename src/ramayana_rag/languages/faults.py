"""Finds faults in a translated line without a language model: foreign letters, wrong names and wrong numbers.

After the agents: a checked answer must not become wrong when it is translated.
"""
import json  # names are kept in a file
import re  # finds words and numbers
from functools import lru_cache  # reads the file once

from ramayana_rag.languages.known import HERE, LANGUAGES, script_of  # scripts

OTHER_NAMES = {"Raghava": "Rama", "Ramachandra": "Rama", "Janaki": "Sita", "Vaidehi": "Sita", "Vibhishana": "Bibishana", "Indrajit": "Indrajita", "Vishwamitra": "Vishvamitra", "Dasharatha": "Dasaratha", "Kausalya": "Kaushalya"}  # one person, several names
_TENS = {word: 10 * number for number, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}  # 20 to 90
_TEENS = {word: number for number, word in enumerate("ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(), 10)}  # 10 to 19
_ONES = {word: number for number, word in enumerate("one two three four five six seven eight nine".split(), 1)}  # after a ten
_NUMBER = re.compile(rf"\b(?:({'|'.join(_TENS)})(?:[- ]({'|'.join(_ONES)}))?|({'|'.join(_TEENS)}))\b", re.IGNORECASE)  # ten to ninety-nine in words
_HONOUR = re.compile(r"^(?:श्री|શ્રી|শ্রী|ਸ਼੍ਰੀ|శ్రీ|ಶ್ರೀ|ശ്രീ|ஸ்ரீ)")  # may stand before a name in the same word
COMMON_WORDS = {"Bali", "Khara", "Dushana", "Janaka"}  # their letters also begin ordinary words, such as the Hindi word for "the one who"


@lru_cache(maxsize=1)  # it never changes
def _names() -> dict[str, dict[str, list[str]]]:  # by language, then by English name
    """Return how the main names are written; the first spelling is the usual one, the others are accepted too."""
    return json.loads((HERE / "names.json").read_text(encoding="utf-8"))  # for the nine Indian languages


def in_digits(line: str) -> str:  # pure
    """Return a line with numbers from ten on as digits, because "fourteen years" once became "four years"."""
    return _NUMBER.sub(lambda found: str(_TENS[found[1].lower()] + _ONES.get((found[2] or "").lower(), 0) if found[1] else _TEENS[found[3].lower()]), line)  # digits are copied


def names_in(line: str) -> list[str]:  # pure
    """Return the main names of an English line, each once."""
    known = {**{name: name for name in _names()["hi"]}, **OTHER_NAMES}  # the list is the same for every language
    return list(dict.fromkeys(known[word] for word in re.findall(r"[A-Z][a-z]+", line) if word in known))  # in their order


def spellings(lines: list[str], code: str) -> str:  # pure
    """Return how the names in some English lines are written in a language, as a list for the model; empty for Latin letters."""
    table = _names().get(code, {})  # none for French, German and Spanish
    return ", ".join(f"{name} = {table[name][0]}" for name in names_in(" ".join(lines)) if table)  # only those that occur


def _names_written(line: str, code: str) -> set[str]:  # names in the translation
    """Return the main names in a translated line, under their English form."""
    table = _names().get(code)  # none for Latin letters
    if table is None:  # names stay as they are
        return set(names_in(line))  # the same search as in English
    words = [word for part in re.split(r"[\s\-,.;:!?\"'()\u0964\u201c\u201d\u2018\u2019]+", line) for word in (part, _HONOUR.sub("", part)) if word]  # with and without the honour
    found = set()  # nothing yet
    for name, stems in table.items():  # endings differ, so only the beginning counts
        if any(word.startswith(stem) and not word.startswith(tuple(_book(stem, code))) for word in words for stem in stems):  # but not the name of the book
            found.add(name)  # it is there
    return found  # under English names


def _book(stem: str, code: str) -> list[str]:  # words that begin like Rama but mean the book
    """Return the beginning of the word Ramayana in the script of a language."""
    signs = {"hi": "ाय", "mr": "ाय", "gu": "ાય", "bn": "ায", "pa": "ਾਇ", "te": "ాయ", "kn": "ಾಯ", "ml": "ായ", "ta": "ாய"}  # what follows the letters of Rama
    return [stem + signs[code]] if code in signs else []  # such as the Hindi word


def _numbers(line: str) -> set[str]:  # for comparing
    """Return the numbers of a line from ten on, in Western digits; 10,000 and "10 thousand" count as the same."""
    found = re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d)", "", line))  # Python knows the digits of every script
    return {str(int(number)).rstrip("0") for number in found if int(number) >= 10}  # without zeros at the end


def faults(english: str, translated: str, code: str) -> list[str]:  # pure
    """Return what is wrong with a translated line, in words for the model; an empty list when nothing was found."""
    language, wrong = LANGUAGES[code], []  # nothing found yet
    if not translated.strip():  # left out
        return ["it is missing"]  # nothing else to say
    foreign = sorted({letter for letter in translated if letter.isalpha() and script_of(letter) != language.script})  # such as a Chinese sign in Tamil
    if foreign:  # a word that was not translated, or a slip
        wrong.append(f"it holds letters that are not {language.letters}: {' '.join(foreign[:8])}")  # which ones
    asked, written = set(names_in(english)), _names_written(translated, code)  # both sides
    added = written - asked - COMMON_WORDS  # certainly names
    if added:  # the worst fault: another person
        wrong.append(f"it names {', '.join(sorted(added))}, not in the English line")  # who
    if asked - written:  # nobody knows who is meant
        wrong.append(f"the name {', '.join(sorted(asked - written))} is missing")  # who
    if _numbers(in_digits(english)) != _numbers(translated):  # fourteen years are not four
        wrong.append("a number is different or missing")  # copied digits would be right
    return wrong  # what the model has to repair
