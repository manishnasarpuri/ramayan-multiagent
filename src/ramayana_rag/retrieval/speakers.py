"""Finds out who speaks in a paragraph of the book, by rules and without a language model.

Used by the critic agent. It stays silent whenever the book does not say it plainly.
"""
import re  # finds names, verbs of speaking and quotation marks
from dataclasses import dataclass  # record of a speech

from ramayana_rag.retrieval.aliases import canonical_name  # one spelling per person

SPEAKING = r"(?:said|saying|says|spoke|spake|replied|answered|cried|exclaimed|addressed|enquired|inquired|asked|uttered|began|continued|declared)"  # how the translation introduces a speech
PEOPLE = {canonical_name(name) for name in ("Rama", "Ramachandra", "Sita", "Janaki", "Lakshmana", "Hanuman", "Ravana", "Bibishana", "Vibhishana", "Kaikeyi", "Dasaratha", "Bharata", "Manthara", "Kaushalya", "Sumitra", "Shatrughna", "Sumantra", "Sugriva", "Bali", "Tara", "Angada", "Jambavan", "Jatayu", "Sampati", "Kumbhakarna", "Indrajita", "Maricha", "Shurpanakha", "Khara", "Mandodari", "Vasishtha", "Vishwamitra", "Janaka", "Narada", "Valmiki", "Agastya", "Guha", "Shabari", "Trijata", "Prahasta", "Mainaka", "Surasa", "Lava", "Kusha")}  # those who speak most
_ALSO = {"raghava": "rama", "saumitri": "lakshmana"}  # family names that the translation uses for one person when somebody speaks
WOMEN = {"sita", "kaikeyi", "manthara", "kaushalya", "sumitra", "tara", "shurpanakha", "mandodari", "shabari", "trijata", "surasa"}  # for "she said"
_NAME = re.compile(r"\b[A-Z][a-z]+\b")  # a word with a capital letter
_INTRODUCTION = re.compile(rf"(?P<before>[^.!?\"\u201c\u201d]{{0,260}}?)\b{SPEAKING}\b(?P<after>[^.!?\"\u201c\u201d]{{0,160}}?)[:;,\u2014\-\s]*[\"\u201c]", re.DOTALL)  # words before a quotation
_NOT_SUBJECT = re.compile(r"\b(?:of|to|by|with|from|at|on|for|hearing|seeing|beholding|addressing|approaching|towards|unto|near|before|against|than|O|seating|embracing|perceiving|observing|causing|leaving|finding)\s+(?:the\s+|that\s+|his\s+|her\s+)?(?:\w+\s+){0,2}$", re.IGNORECASE)  # the name after these words is not the one who speaks

_FIRST = re.compile(r"^(?:Then|Thereupon|Thereat|Now|Meanwhile|Meantime|On this|At this|Whereupon|And|But)?,?\s*(?:the\s+)?(?:\w+\s+){0,2}?(?:Shri\s+|King\s+|Queen\s+|Prince\s+|Princess\s+)?(?P<name>[A-Z][a-z]+),?\s+(?:seeing|hearing|beholding|addressing|perceiving|embracing|approaching|having)\b")  # subject, then what the person does first
_PRONOUN = re.compile(r"\b(?P<who>he|she)\s+(?:\w+\s+){0,3}$", re.IGNORECASE)  # "he said", "she then again said"
_OPENING = re.compile(r"^(?:Then|Thereupon|Thereat|Now|Meanwhile|Meantime|And|But)?,?\s*(?:the\s+)?(?:\w+\s+){0,2}?(?:Shri\s+|King\s+|Queen\s+|Prince\s+|Princess\s+)?(?P<name>[A-Z][a-z]+)(?:,|\s+(?!and\b|or\b))")  # a sentence that begins with its subject
_CLOSED = re.compile(r"(?<=[.!?,;\w'\u2019])\s?[\"\u201d](?=\s|$)")  # a quotation mark behind the last word of a speech

_INNER = re.compile(r"\s*['\u2018*]")  # a second mark behind the first: somebody repeats what another one said; the scan often shows a star
_INNER_END = re.compile(r"[.!?,]\s?['\u2019](?=[\s\"\u201d]|$)|\n\s*\n\s*[\"\u201c](?!\s*['\u2018*])")  # its closing mark, or a new paragraph without the second mark


@dataclass(frozen=True)  # immutable record
class Speech:  # one introduction
    """Where a speech begins and who speaks; the speaker is empty when the book only says he or she."""

    start: int  # position of the quotation mark
    speaker: str  # canonical name


def person(word: str) -> str:  # one spelling per person
    """Return the plain name of a person for any spelling, epithet or family name."""
    name = canonical_name(word)  # known variants
    return _ALSO.get(name, name)  # and family names


def people_in(text: str) -> list[str]:  # pure function
    """Return the known people named in a text, in order, each once, in one spelling."""
    return list(dict.fromkeys(name for name in map(person, _NAME.findall(text)) if name in PEOPLE))  # variants count as one


def _subject(before: str) -> str:  # who stands before the verb
    """Return the person who does the speaking in the words before the verb, or nothing when that is not plain."""
    clean = " ".join(before.split())  # one line
    first = _FIRST.match(clean)  # as in "Then Lakshmana, seeing Bibishana, Sugriva and the monkeys,"
    if first:  # the sentence begins with its subject
        name = person(first["name"])  # one spelling
        return name if name in PEOPLE else ""  # somebody unknown is nobody
    if len(people_in(clean[-90:])) > 2:  # a list of names
        return ""  # any of them, or somebody before them
    for match in reversed(list(_NAME.finditer(clean))):  # the nearest name first
        name, left = person(match.group()), clean[:match.start()].split()  # one spelling, and the words before it
        if name in PEOPLE and left and (left[-1] == "and" or re.fullmatch(r"[a-z]+(?:ed|ght|ld)", left[-1])):  # "and Rama" may be a second subject, "feared Ravana" is somebody else's deed
            return ""  # not plain
        if name in PEOPLE and not _NOT_SUBJECT.search(clean[:match.start()]) and not re.match(r"'s\b", clean[match.end():]):  # not "of Rama", not "Rama's"
            between = clean[match.end():]  # words between the name and the verb
            return "" if re.search(r"\b(?:he|she|they|who)\b", between) else name  # a pronoun may mean somebody else
    return ""  # nobody is named


def _earlier(narration: str, pronoun: str, clause: str) -> str:  # who is "he"
    """Return the person with whom the nearest earlier sentence of the narrator begins, when that fits "he" or "she", or nothing."""
    if any(not _NOT_SUBJECT.search(clause[:match.start()]) for match in _NAME.finditer(clause) if person(match.group()) in PEOPLE):  # as in "When Rama beheld the hut, he said"
        return ""  # he may be this person
    for sentence in reversed(re.split(r"(?<=[.!?])\s+", " ".join(narration.split()))[-3:]):  # the last few sentences
        opening = _OPENING.match(sentence)  # does it begin with a name
        if opening and person(opening["name"]) in PEOPLE:  # with a known one
            name = person(opening["name"])  # one spelling
            return name if (name in WOMEN) == (pronoun.lower() == "she") and name not in people_in(clause) else ""  # "speaking to Rama, he said" is not Rama
        if people_in(sentence) or re.search(r"\b(?:king|monarch|queen|sage|prince|princess|titan|monkey|charioteer|minister|he|she)\b", sentence, re.IGNORECASE):  # somebody else came into it
            return ""  # not plain any more
    return ""  # nobody was named


def speeches(chapter: str) -> list[Speech]:  # pure function
    """Return every introduced speech of a chapter, in order."""
    found = []  # one for each
    for match in _INTRODUCTION.finditer(chapter):  # from the beginning
        speaker, pronoun = _subject(match["before"]), _PRONOUN.search(match["before"])  # named, or he and she
        if not speaker and pronoun:  # look one step back
            closings = [mark.end() for mark in _CLOSED.finditer(chapter, 0, match.start("before"))]  # the narrator speaks after a closed quotation
            speaker = _earlier(chapter[closings[-1] if closings else 0:match.start("before")], pronoun["who"], match["before"])  # his last words
        found.append(Speech(match.end() - 1, speaker))  # keep it
    return found  # in order


def speaker_at(chapter: str, position: int) -> str:  # pure function
    """Return who speaks at a position of the chapter, or nothing when the book does not say it plainly or nobody is speaking there."""
    before = [speech for speech in speeches(chapter) if speech.start <= position]  # everything up to there
    if not before:  # the story has not come to a speech yet
        return ""  # the narrator
    last = before[-1]  # the speech that may still go on
    if _INNER.match(chapter, last.start + 1) and _INNER_END.search(chapter, last.start + 2, position + 1):  # a repeated speech that is over
        return ""  # the one who repeated it goes on, but the scan does not show plainly enough who that is
    ended = any(not chapter[:match.start()].endswith("\n") for match in _CLOSED.finditer(chapter, last.start + 2, position))  # closed before the position
    return "" if ended else last.speaker  # the narrator, or this person
