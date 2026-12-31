"""The critic agent: checks whether the right person is named as the speaker, and corrects it. It uses no language model.

The checker makes sure that a quotation is in the book; the critic makes sure who says it.
A sentence that turns speaker and listener around without a quotation is taken out, because code cannot write a new one.
It changes a sentence only when the book names the speaker plainly and the sentence names only other people.
"""
import re  # finds quotations and verbs of speaking
from typing import Callable  # type of the chapter source

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.reasoning.citations import extract_citations  # sources of a sentence
from ramayana_rag.retrieval.speakers import PEOPLE, SPEAKING, WOMEN, people_in, person, speaker_at, speeches  # who speaks in the book

_QUOTATION = re.compile(r'["\u201c]([^"\u201c\u201d]{3,})["\u201d]')  # words of the book
_SAYS = re.compile(r"(?<!\bas )\b(?:sa(?:id|ys?|ying)|t(?:old|ells?|elling)|cr(?:ied|ies|y|ying)|ask(?:s|ed|ing)?|declar(?:es?|ed|ing)|exclaim(?:s|ed|ing)?|stat(?:es?|ed|ing)|repl(?:y|ies|ied|ying)|answer(?:s|ed|ing)?|lament(?:s|ed|ing)?|call(?:s|ed|ing)|speak(?:s|ing)?|spoke|warn(?:s|ed|ing)?|words)\b", re.IGNORECASE)  # the sentence lets somebody speak; "as stated in" does not
_URGES = re.compile(r"\b(?:urg(?:es|ed|ing)|tell(?:s|ing)|told|ask(?:s|ed|ing)|advis(?:es|ed|ing)|warn(?:s|ed|ing)|persuad(?:es|ed|ing)|instruct(?:s|ed|ing)|command(?:s|ed|ing)|remind(?:s|ed|ing)|assur(?:es|ed|ing)|address(?:es|ed|ing)|begg(?:ed|ing)|begs|implor(?:es|ed|ing)|order(?:s|ed|ing))\s+(?:(?:King|Queen|Prince|Princess|Shri|his|her|brother|wife|husband|the)\s+){0,3}(?P<listener>[A-Z][a-z]+)")  # one person speaks to another
_TO = re.compile(r"(?<!\b[Aa]ccording )\b(?:un)?to\s+(?:(?:King|Queen|Prince|Princess|Shri|his|her|brother|wife|husband|the)\s+){0,3}(?P<listener>[A-Z][a-z]+)")  # "said to Rama", but "according to Rama" makes him the speaker
_PRONOUN = re.compile(r"\b(?:he|she|they)\b", re.IGNORECASE)  # said instead of a name
_HEADING = re.compile(r"\s*(?:(?:What|The|A)\b[\w ]{2,30}:\s+)?")  # such as "What they feel:", in which "they" is nobody who speaks
SHORTEST = 4  # words of a quotation that is worth a sentence of its own; "cruel-hearted" is not
_SENTENCE = re.compile(r'(?<=[.!?\]])\s+(?=[A-Z"\u201c])')  # between two sentences
_ROLES = {"king": "dasaratha", "queen": "kaikeyi"}  # said instead of the name, in the second book only
_SHOWN = {"bibishana": "Vibhishana"}  # better known than the book's spelling


class CriticAgent:  # one job: who says it
    """Compares the speaker named in the answer with the speaker in the book."""

    def __init__(self, chapter: Callable[[str], str | None]) -> None:  # injected
        """Keep the source of whole chapters, because a speech may begin some paragraphs earlier."""
        self._chapter = chapter  # by name, such as 'Ayodhya 12'

    def run(self, board: Board) -> None:  # when the checker is done
        """Correct the checked text on the board and report every change."""
        board.text, changes = self.review(board.text)  # the whole answer
        if changes:  # something was corrected
            board.trace.append(f"critic: speaker corrected in {len(changes)} sentence{'s' if len(changes) > 1 else ''}")  # for the page
        question_log.step("Critic", "no speaker had to be corrected" if not changes else f"{len(changes)} speaker{'s' if len(changes) > 1 else ''} corrected", *(f"- {change}" for change in changes))  # the verdict

    def review(self, text: str) -> tuple[str, list[str]]:  # also used while the answer grows
        """Return the text with corrected speakers, and what was changed."""
        lines, changes = [], []  # finished lines and remarks
        for line in text.splitlines():  # parts or points
            sentences = _SENTENCE.split(line)  # one after the other
            for number, sentence in enumerate(sentences):  # each on its own
                turned = self._turned(sentence)  # speaker and listener changed places
                if turned:  # certainly
                    heading = re.match(r"\s*(?:\d+[.)]\s+|[A-Z][\w ]{3,30}:\s+)?", sentence).group()  # number or heading stays
                    sentences[number] = heading if heading.strip() and len(sentences) > 1 else ""  # the sentence goes
                    changes.append(f"taken out, because in the book {turned}: {sentence[len(heading):][:90]}")  # for the report
                    continue  # nothing else to check in it
                speaker, quotation, wrong = self._mistake(sentence)  # is somebody else speaking
                if speaker:  # yes
                    name = _SHOWN.get(speaker, speaker.capitalize())  # as people know it
                    start = re.match(r"\s*(?:\d+[.)]\s+|[A-Z][\w ]{3,30}:\s+)?", sentence).group()  # number or heading
                    sentences[number] = f"{start}In the book, it is {name} who says: \"{quotation}\" {''.join(f'[{tag}]' for tag in extract_citations(sentence))}."  # only what is certain
                    changes.append(f"\"{quotation[:60]}\" is said by {name}, not by {' or '.join(_SHOWN.get(who, who.capitalize()) for who in wrong)}")  # for the report
            whole = re.sub(r"  +", " ", " ".join(filter(None, sentences)))  # put together again
            if re.sub(r"^\s*\d+[.)]\s*$", "", whole).strip():  # not only a number is left
                lines.append(whole)  # keep it
        number = 0  # points are counted again when one had to go
        for position, line in enumerate(lines) if changes else ():  # nothing changes otherwise
            if re.match(r"\s*\d+[.)]\s", line):  # a numbered point
                number += 1  # the next one
                lines[position] = re.sub(r"^\s*\d+[.)]", f"{number}.", line)  # without a gap
        return "\n".join(lines), changes  # both

    def _turned(self, sentence: str) -> str:  # without a quotation
        """Return who really speaks to whom when the cited paragraphs plainly say the opposite of the sentence, or nothing."""
        found = _URGES.search(sentence)  # A urges B
        if not found or person(found["listener"]) not in PEOPLE:  # nobody we know is spoken to
            return ""  # nothing to compare
        speakers, listener = people_in(sentence[:found.start()]), person(found["listener"])  # A and B
        if len(speakers) != 1 or speakers[0] == listener:  # not plain who speaks
            return ""  # leave it
        real = set()  # who introduces a speech in the cited paragraphs, and to whom
        for tag in extract_citations(sentence):  # every source
            place, _, numbers = tag.partition(":")  # chapter and paragraph
            parts = (self._chapter(place) or "").split("\n\n")  # paragraphs
            text = parts[int(numbers.split("-")[0]) - 1] if 1 <= int(numbers.split("-")[0]) <= len(parts) else ""  # the first one named
            real |= {(speech.speaker, bool(re.search(rf"\b{SPEAKING}\b[^.!?\"]{{0,60}}\b{speakers[0].capitalize()}\b", text[:speech.start], re.IGNORECASE))) for speech in speeches(text)} or {("", False)}  # an unnamed one makes it unclear
        return f"{listener.capitalize()} speaks to {speakers[0].capitalize()}" if real and all(who == listener and to for who, to in real) else ""  # all of them the other way round

    def _mistake(self, sentence: str) -> tuple[str, str, list[str]]:  # one sentence
        """Return the real speaker, the quotation and the people named instead; empty when nothing is certainly wrong."""
        found = _QUOTATION.search(sentence)  # the first quotation
        if not found or len(found[1].split()) < SHORTEST or not _SAYS.search(sentence[:found.start()]):  # only a word or two, or nobody is said to speak
            return "", "", []  # nothing to compare
        named = self._named(sentence[:found.start()])  # who seems to speak
        if named is None:  # "he" or "she" may be anybody
            return "", "", []  # not plain enough to correct
        named = named or [_ROLES[role] for role in _ROLES if re.search(rf"\b{role}\b", sentence[:found.start()], re.IGNORECASE) and "[Ayodhya" in sentence]  # or by the title
        for tag in extract_citations(sentence) if named else []:  # where the words should be
            speaker = self._speaker(tag, found[1])  # who says them there
            if speaker:  # plainly named
                return ("", "", []) if speaker in named or speaker in people_in(sentence) else (speaker, found[1], named)  # right, or certainly wrong
        return "", "", []  # the book does not say it plainly

    @staticmethod  # needs no instance state
    def _named(before: str) -> list[str] | None:  # the words before a quotation
        """Return the people who may be meant as its speaker, without those who are spoken to, or None when only "he" or "she" speaks."""
        for match in reversed([*_URGES.finditer(before), *_TO.finditer(before)]):  # everybody who is spoken to
            before = before[:match.start("listener")] + "_" * len(match["listener"]) + before[match.end("listener"):]  # no longer a name, and all positions stay
        pronouns = list(_PRONOUN.finditer(before, _HEADING.match(before).end()))  # every "he" and "she" behind the heading
        if not pronouns:  # only names
            return people_in(before)  # all of them
        last = pronouns[-1].group().lower()  # the one nearest to the quotation
        fitting = [name for name in people_in(before[:pronouns[-1].start()]) if last != "they" and (name in WOMEN) == (last == "she")]  # whom it may stand for
        return fitting if people_in(before[:pronouns[0].start()]) and fitting else None  # the sentence has to begin with a name

    def _speaker(self, tag: str, quotation: str) -> str:  # one place
        """Return who says a quotation in the cited paragraph, or nothing."""
        place, _, numbers = tag.partition(":")  # chapter and paragraph
        parts = (self._chapter(place) or "").split("\n\n")  # paragraphs
        first = int(numbers.split("-")[0])  # a range begins here
        if not 1 <= first <= len(parts):  # no such paragraph
            return ""  # nothing to say
        before = len("\n\n".join(parts[:first - 1])) + (2 if first > 1 else 0)  # where it begins in the chapter
        words = re.compile(r"\W+".join(map(re.escape, re.findall(r"\w+", quotation))), re.IGNORECASE)  # punctuation and line breaks may differ
        match = words.search(parts[first - 1])  # the quotation itself
        return speaker_at("\n\n".join(parts), before + match.start()) if match else ""  # nothing when it stands elsewhere
