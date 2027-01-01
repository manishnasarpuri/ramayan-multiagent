"""The translating agent: puts a question into English, and the finished answer into the language of the reader.

Around all other agents: they work in English, like the book, so every source, quotation and speaker is checked before anything is translated.
"""
import re  # sources and numbers of lines
import time  # how long the translation takes
from collections import OrderedDict  # drops the oldest entry first
from contextlib import closing  # stops the model when nobody reads any more
from dataclasses import replace  # copy of the answer with other words
from typing import Callable, Iterator  # types of the model name and the streaming methods

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.domain.models import Answer  # the finished answer
from ramayana_rag.domain.protocols import ChatModel  # the interface this agent depends on
from ramayana_rag.languages.faults import faults, in_digits, spellings  # finds wrong translations
from ramayana_rag.languages.known import ENGLISH, LANGUAGES, answer_language, needs_english, split_heading, written_in  # which language
from ramayana_rag.llm.errors import LLMUnavailableError, ReplyCut  # the model failed or stopped early
from ramayana_rag.reasoning.plain_words import only_words  # no HTML and no links
from ramayana_rag.reasoning.prompts import question_messages, translation_messages  # prompt text lives in prompts.py

KEPT = 2000  # translated questions and lines remembered while the app runs
_SOURCE = re.compile(r"\s*\[[^\[\]]*\d+:\d+[^\[\]]*\]")  # one source in an answer
_POINT = re.compile(r"^\s*(?:\d+[.)]|[-*\u2022])\s+")  # the start of a point
_LINE = re.compile(r"^\s*(\d+)\s*\|\s*(.*\S)")  # a translated line with its number


def _parts(line: str) -> tuple[str, str, str]:  # pure
    """Return what stands before the words of a line, the words without sources, and the sources."""
    point = _POINT.match(line)  # number or bullet
    start, rest = (point[0], line[point.end():]) if point else ("", line)  # it stays as it is
    heading, words = split_heading(rest)  # the page knows the English headings and shows them in the right language
    return f"{start}{heading}: " if heading else start, _SOURCE.sub("", words).strip(), "".join(dict.fromkeys(_SOURCE.findall(line)))  # sources move to the end of the line, each once


class TranslatorAgent:  # one job: other languages
    """Passes English questions on unchanged; for all others it translates before and after the work of the team."""

    def __init__(self, agent, chat: ChatModel, model: Callable[[], str] = lambda: "", freer: ChatModel | None = None) -> None:  # all injected
        """Keep the team, the model, the name of the model in use and the same model with a little chance, for a second try."""
        self._freer = freer or chat  # with the same settings it would repeat its slip
        self._agent, self._chat, self._model = agent, chat, model  # the team does everything else
        self._known: OrderedDict[tuple[str, str, str], str] = OrderedDict()  # by model, language and text

    def stream(self, question: str, kanda: str | None = None, conversation: str | None = None, quick: bool = False, picture: str | None = None, thoughtful: bool = False, language: str | None = None) -> Iterator[tuple[str, object]]:  # same events as the team
        """Yield the events of the team; the answer is replaced line by line by its translation."""
        code, english = answer_language(question, language), question  # nothing to do for English
        if needs_english(question, language):  # the search and the rules know only English
            yield "status", "Reading your question"  # a second or two
            english = self._question(question)  # one short call of the model
        changed = english != question  # shown in the report and below the answer
        for name, payload in self._agent.stream(english, kanda, conversation, quick, picture, thoughtful):  # the usual work
            if changed:  # the report on this question has begun now
                question_log.step("Translator", f"understood \"{question}\" as \"{english}\"")  # what is searched for
                changed = False  # said once
            if name != "final":  # progress, and the lines in English until they are replaced
                yield name, payload  # pass it on
                continue  # not finished
            if english != question:  # the reader can object
                payload = replace(payload, trace=[f"question in English: {english}", *payload.trace])  # in the steps
            if code == ENGLISH:  # finished
                yield name, payload  # as it is
            else:  # the last step
                yield from self._answer(payload, code)  # line by line

    def _question(self, question: str) -> str:  # before the search
        """Return a question in English, or unchanged when the reply cannot be used."""
        key = (self._model(), ENGLISH, question)  # asked before
        if key not in self._known:  # a new one
            reply = self._chat.chat("generator", question_messages(question), False).strip()  # one line
            english = reply.splitlines()[0].strip().strip("\"\u201c\u201d") if reply else ""  # without quotation marks
            if not english or written_in(english):  # nothing, or still in other letters
                return question  # the search by meaning may find something
            self._keep(key, english)  # for a repeat
        return self._known[key]  # in English

    def _answer(self, answer: Answer, code: str) -> Iterator[tuple[str, object]]:  # after all checks
        """Yield the answer again and again with one more translated line, and at the end the whole."""
        began = time.monotonic()  # for the report
        lines = [line for line in answer.text.splitlines() if line.strip()]  # one point or part each
        extra = [text for text in (answer.missing, answer.seen) if text]  # remarks beside the answer
        parts = [_parts(line) for line in lines] + [("", text, "") for text in extra]  # words apart from sources
        done: dict[int, str] = {}  # translated words by position
        for _ in self._translate([in_digits(words) for _, words, _ in parts], code, done):  # as each is finished
            yield "partial", "\n".join(self._join(parts[at], done.get(at)) for at in range(len(lines)))  # the rest is still in English
        left = [at for at, part in enumerate(parts) if at not in done and part[1]]  # not good enough twice
        remarks = iter([done.get(at, parts[at][1]) for at in range(len(lines), len(parts))])  # in the same order
        missing, seen = next(remarks) if answer.missing else answer.missing, next(remarks) if answer.seen else answer.seen  # those that exist
        if left:  # better in English than wrong
            count = f"{len(left)} line{'s' if len(left) != 1 else ''}"  # how many
            missing = " ".join(filter(None, [missing, f"{count} could not be translated reliably into {LANGUAGES[code].name} and stayed in English."]))  # say so
        seconds = time.monotonic() - began  # of this step
        question_log.note(f"Translated into {LANGUAGES[code].name} in {seconds:.1f} s; {len(left)} of {len(parts)} lines stayed in English.")  # below the report
        yield "final", replace(answer, text="\n".join(self._join(part, done.get(at)) for at, part in enumerate(parts[:len(lines)])), missing=missing, seen=seen, english=answer.text, language=code,  # the checked text goes with it
                               trace=[*answer.trace, f"translated into {LANGUAGES[code].name} in {seconds:.0f} seconds"])  # one step more

    @staticmethod  # needs no instance state
    def _join(part: tuple[str, str, str], words: str | None) -> str:  # one line
        """Return a line with its number or heading, its words and its sources."""
        return f"{part[0]}{words or part[1]}{part[2]}"  # English until it is translated

    def _translate(self, lines: list[str], code: str, done: dict[int, str]) -> Iterator[None]:  # fills done
        """Translate the lines and yield after each good one; lines with faults are tried once more, together with what was wrong."""
        model = self._model()  # every model translates in its own way
        for at, line in enumerate(lines):  # an answer from memory was translated before
            if (model, code, line) in self._known:  # the same words
                done[at] = self._known[model, code, line]  # no call
        wrong: dict[int, list[str]] = {at: [] for at, line in enumerate(lines) if line and at not in done}  # what is left, and why
        for chat in (self._chat, self._freer):  # a second chance
            if not wrong:  # all good
                return  # done
            asked, wrong = wrong, {at: ["it is missing"] for at in wrong}  # until it arrives
            hints = {at + 1: found for at, found in asked.items() if found}  # numbers as the model sees them
            try:  # the English answer must not be lost
                for at, words in self._replies(chat, translation_messages({at + 1: lines[at] for at in asked}, LANGUAGES[code], spellings([lines[at] for at in asked], code), hints)):  # one call
                    if at not in wrong:  # a number that was not asked for, or a line that is good already
                        continue  # ignore it
                    found = faults(lines[at], words, code)  # letters, names and numbers
                    if found:  # not good enough
                        wrong[at] = found  # try again with the reason
                        continue  # the English line stays for now
                    del wrong[at]  # good
                    done[at] = words  # use it
                    self._keep((model, code, lines[at]), words)  # for a repeat
                    yield  # something new
            except LLMUnavailableError as error:  # the model is gone
                question_log.note(f"The translation broke off: {error}")  # in the report
                return  # what is there can be used

    def _replies(self, chat: ChatModel, messages: list[dict]) -> Iterator[tuple[int, str]]:  # one call of the model
        """Yield the position and the words of each translated line as soon as it is complete."""
        text = ""  # not yet a whole line
        try:  # the reply may be too long
            with closing(chat.stream("generator", messages)) as pieces:  # closed when the reader leaves
                for piece in pieces:  # a few letters
                    *whole, text = (text + piece).split("\n")  # the last one is unfinished
                    yield from self._numbered(whole)  # finished lines
        except ReplyCut:  # stopped at the greatest length
            return  # half a line is of no use
        yield from self._numbered([text])  # the last one

    @staticmethod  # needs no instance state
    def _numbered(lines: list[str]) -> Iterator[tuple[int, str]]:  # reads the form asked for in the prompt
        """Yield position and words of every line that starts with its number and a bar."""
        for found in filter(None, map(_LINE.match, lines)):  # anything else is talk
            yield int(found[1]) - 1, only_words(found[2])  # positions count from zero

    def _keep(self, key: tuple[str, str, str], words: str) -> None:  # remembers a translation
        """Remember a translation and drop the oldest above the limit."""
        self._known[key] = words  # newest last
        while len(self._known) > KEPT:  # too many
            self._known.popitem(last=False)  # the oldest goes first
