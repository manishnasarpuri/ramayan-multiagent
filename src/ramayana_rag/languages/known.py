"""The languages the app speaks, and how it recognises them. No language model is needed for this.

Before and after the agents: the book, the search and all checks are in English, so the app has to know when something must be translated.
"""
import json  # headings are kept in a file
import re  # finds words
import unicodedata  # knows to which script a letter belongs
from dataclasses import dataclass  # record of one language
from functools import lru_cache  # reads the file once
from pathlib import Path  # location of the file

from ramayana_rag.reasoning.prompts import INTERPRETATIONS, THOUGHTFUL_PARTS  # headings of a thoughtful answer

ENGLISH = "en"  # the language of the book
HERE = Path(__file__).parent  # names and headings lie beside this file


@dataclass(frozen=True)  # immutable record
class Language:  # one language
    """What the app has to know about a language."""

    name: str  # in English, for the model
    own: str  # as its speakers write it, for the page
    script: str = "LATIN"  # beginning of the Unicode names of its letters
    letters: str = "Latin"  # name of the script, for the model
    voice: str = ""  # region of the voice on a Mac


LANGUAGES = {  # by their international short name
    "en": Language("English", "English", voice="en_IN"),  # needs no translation
    "hi": Language("Hindi", "हिन्दी", "DEVANAGARI", "Devanagari", "hi_IN"),  # the most common
    "mr": Language("Marathi", "मराठी", "DEVANAGARI", "Devanagari", "mr_IN"),  # same letters as Hindi, so it has to be chosen
    "gu": Language("Gujarati", "ગુજરાતી", "GUJARATI", "Gujarati", "gu_IN"),  # west
    "bn": Language("Bengali", "বাংলা", "BENGALI", "Bengali", "bn_IN"),  # east
    "pa": Language("Punjabi", "ਪੰਜਾਬੀ", "GURMUKHI", "Gurmukhi", "pa_IN"),  # north
    "te": Language("Telugu", "తెలుగు", "TELUGU", "Telugu", "te_IN"),  # south
    "ta": Language("Tamil", "தமிழ்", "TAMIL", "Tamil", "ta_IN"),  # south
    "kn": Language("Kannada", "ಕನ್ನಡ", "KANNADA", "Kannada", "kn_IN"),  # south
    "ml": Language("Malayalam", "മലയാളം", "MALAYALAM", "Malayalam", "ml_IN"),  # south
    "fr": Language("French", "Français", voice="fr_FR"),  # Latin letters, so it has to be chosen
    "de": Language("German", "Deutsch", voice="de_DE"),  # the same
    "es": Language("Spanish", "Español", voice="es_ES"),  # the same
}
_COMMON = set("what why who whom whose how where when which the is are was were did does do of and tell explain describe about in to from".split()) - {"do", "in", "to"}  # words of English questions; those three exist in other languages too


def script_of(letter: str) -> str:  # pure
    """Return the script of a letter, such as TAMIL."""
    return unicodedata.name(letter, "").split(" ")[0]  # its official name begins with it


def written_in(text: str) -> str | None:  # pure
    """Return the language whose script most letters of a text use, or None for Latin letters and unknown scripts."""
    counted: dict[str, int] = {}  # letters of each script
    for letter in filter(str.isalpha, text):  # no signs or numbers
        counted[script_of(letter)] = counted.get(script_of(letter), 0) + 1  # one more
    most = max(counted, key=counted.get, default="LATIN")  # the script used most
    return next((code for code, language in LANGUAGES.items() if language.script == most and most != "LATIN"), None)  # the first one, so Devanagari counts as Hindi


def looks_english(text: str) -> bool:  # pure
    """Return True when a question in Latin letters holds a common English word; "Sita ko Ravan kaise le gaya" does not."""
    return written_in(text) is None and bool(_COMMON & set(re.findall(r"[a-z]+", text.lower())))  # one is enough


def answer_language(question: str, chosen: str | None) -> str:  # pure; the page and the engine decide in the same way
    """Return the language of the answer: the chosen one, otherwise that of the question."""
    return chosen if chosen in LANGUAGES else written_in(question) or ENGLISH  # nothing chosen: answer as asked


def needs_english(question: str, chosen: str | None) -> bool:  # pure
    """Return True when a question has to be put into English before the search."""
    if written_in(question):  # other letters
        return True  # certainly
    return chosen in LANGUAGES and chosen != ENGLISH and bool(question.strip()) and not looks_english(question)  # Latin letters, but perhaps French


@lru_cache(maxsize=1)  # it never changes
def _headings() -> dict[str, list[str]]:  # one list for each language
    """Return the headings of a thoughtful answer in every language, and at the end the remark on interpretations."""
    return json.loads((HERE / "headings.json").read_text(encoding="utf-8"))  # written once, so they are the same in every answer


def heading_in(heading: str, code: str) -> str:  # pure
    """Return a heading of a thoughtful answer in another language, or unchanged when there is no translation."""
    words = _headings().get(code)  # none for English
    return words[THOUGHTFUL_PARTS.index(heading)] if words and heading in THOUGHTFUL_PARTS else heading  # in the same order


def remark_in(heading: str, code: str) -> str:  # pure
    """Return the remark that a part is an interpretation, or an empty text for all other parts."""
    words = _headings().get(code)  # none for English
    return ("" if heading not in INTERPRETATIONS else words[-1] if words else "an interpretation, not a fact from the book")  # an opinion is marked in every language


def split_heading(line: str) -> tuple[str, str]:  # pure
    """Return the English heading of a line and the rest; the heading is empty for a normal line."""
    heading, colon, rest = line.replace("*", "").partition(":")  # perhaps a heading
    return (heading.strip(), rest.strip()) if colon and heading.strip() in THOUGHTFUL_PARTS else ("", line)  # only the known ones
