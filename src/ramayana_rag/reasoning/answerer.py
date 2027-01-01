"""Writes the answer from the paragraphs that were found, line by line.

Used by the writer agent: reads the passages and writes the answer in one call, the longest step.
"""
import re  # recognises a numbered point
from contextlib import closing  # stops the model when enough is written
from typing import Generator, Iterator  # return types of the line-by-line methods

from ramayana_rag.domain.protocols import ChatModel  # the interface this class depends on
from ramayana_rag.llm.errors import LLMUnavailableError, ReplyCut  # a reply without its end
from ramayana_rag.reasoning.citations import name_numbers  # turns passage numbers into places in the book
from ramayana_rag.reasoning.plain_words import only_words  # no HTML and no links
from ramayana_rag.reasoning.prompts import MOST_POINTS, REFUSAL_SENTENCE, THOUGHTFUL_PARTS, answer_messages, points_messages  # prompt text lives in prompts.py


START_AGAIN = None  # yielded when the lines so far do not count
CUT = object()  # yielded at the end when the reply was stopped before it was finished
_ITEM = re.compile(r"\s*(?:\d+[.)]|[-*\u2022])\s")  # the start of a point
_SOURCE = re.compile(r"[\[\u3010][^\]\u3011]*[\]\u3011]")  # numbers of passages


def _words(line: str) -> str:  # for comparing points
    """Return the words of a point without its number, sources, capitals and punctuation."""
    return " ".join(re.findall(r"\w+", _SOURCE.sub("", _ITEM.sub("", line, count=1)).lower()))  # only what is said


def _refuses(line: str) -> bool:  # is this a refusal
    """Return True when a line says, perhaps under a heading, that the text does not cover the question, and cites nothing."""
    return _words(REFUSAL_SENTENCE) in _words(line) and not _SOURCE.search(line)  # the wording asked for in the prompt


class Answerer:  # one job: writing answers
    """Asks the generator model for the key points, which are the answer unless written text is wanted."""

    def __init__(self, chat: ChatModel, written: bool = False, steadier: ChatModel | None = None):  # models injected so tests can use fakes
        self._chat = chat  # the chat model used for both steps
        self._written = written  # whether the points are turned into text, which takes longer
        self._steadier = steadier  # the same model, set to avoid repeating itself

    def write(self, question: str, hits) -> str:  # returns text with citation tags
        """Return the answer text for the question grounded in the hits, or the refusal when no point was found."""
        finished: list[str] = []  # lines that stand
        for line in self.lines(question, hits):  # as they are written
            if line is not CUT:  # what came before a cut stands
                finished = [] if line is START_AGAIN else [*finished, line]  # forget a try that went wrong
        return "\n".join(finished)  # every line at once

    def lines(self, question: str, hits, thoughtful: bool = False, feelings=(), sides=(), teachings=()) -> Iterator[object]:  # the same answer, line by line
        """Yield each line of the answer, with citation tags, as soon as it is complete; START_AGAIN means that the lines so far do not count, CUT that the end is missing."""
        for line in self._lines(question, hits, thoughtful, feelings, sides, teachings):  # as the model wrote it
            yield only_words(line) if isinstance(line, str) else line  # a question may have asked for something else

    def _lines(self, question: str, hits, thoughtful: bool, feelings, sides, teachings) -> Iterator[object]:  # before cleaning
        """Yield each line as the model wrote it."""
        if thoughtful or not self._written:  # the points are complete, cited statements
            yield from self._points(question, hits, thoughtful, feelings, sides, teachings)  # they are the answer
            return  # no second call
        points = self._chat.chat("generator", points_messages(question, hits), False).strip()  # what must not be left out
        if points.startswith(REFUSAL_SENTENCE):  # the passages do not hold the answer
            yield REFUSAL_SENTENCE  # no second call is needed
            return  # done
        yield name_numbers(self._chat.chat("generator", answer_messages(question, hits, points), False).strip(), hits)  # the written answer

    def _points(self, question: str, hits, thoughtful: bool, feelings=(), sides=(), teachings=()) -> Iterator[str | None]:  # the points while they are written
        """Yield each point; when the model starts to repeat itself, drop that try and write once more with the steadier model."""
        messages = points_messages(question, hits, thoughtful, feelings, sides, teachings)  # the same for both tries, so the passages are read only once
        stuck = yield from self._try(self._chat, messages, hits, thoughtful)  # the usual way
        if stuck and self._steadier is not None:  # what was written before the repeats is often wrong too
            yield START_AGAIN  # the lines so far do not count
            yield from self._try(self._steadier, messages, hits, thoughtful)  # a repeat is still left out here

    def _try(self, chat: ChatModel, messages: list[dict], hits, thoughtful: bool = False) -> Generator[str, None, bool]:  # one reply of the model
        """Yield each finished point once, stop the model after the most points allowed or a refusal, and return True when it repeated a point."""
        waiting, written, seen = "", 0, set()  # text of the line being written, points finished, and their words
        heading = ""  # a heading that stands on a line of its own
        held: list[str] = []  # lines before the first point, such as "A complete answer needs these points:"
        cut = False  # was the reply stopped before it was finished
        try:  # the greatest length may be reached at any piece
            with closing(chat.stream("generator", messages)) as pieces:  # closing it stops the model
                for piece in pieces:  # a few letters at a time
                    *finished, waiting = (waiting + piece).split("\n")  # whole lines and the start of the next
                    for line in filter(str.strip, finished):  # usually none or one; blank lines say nothing
                        if line.strip(" *#:") in THOUGHTFUL_PARTS:  # its text comes on the next line
                            heading = line.strip(" *#:") + ": "  # keep it for then
                            continue  # nothing to show yet
                        if not _words(line) and not _SOURCE.search(line):  # a divider such as "---"
                            continue  # it says nothing, so two of them are no repetition
                        line, heading = heading + line.strip(), ""  # one line for each part
                        if not seen and _refuses(line):  # the passages do not hold the answer
                            yield REFUSAL_SENTENCE  # this and nothing else
                            return False  # stop the model, which would tell something else instead
                        if not seen and not _ITEM.match(line) and not _SOURCE.search(line):  # it says nothing about the book
                            held.append(line.strip())  # shown only when no point follows
                            continue  # wait for the first point
                        if _ITEM.match(line) and written == MOST_POINTS:  # a thoughtful answer goes on after the points
                            continue  # one point too many
                        if _words(line) in seen:  # said before, so the rest would be the same again
                            return True  # stop the model
                        seen.add(_words(line))  # remember it
                        yield name_numbers(line.strip(), hits)  # with places in the book
                        written += bool(_ITEM.match(line))  # count points, not headings
                        if written == MOST_POINTS and not thoughtful:  # the most important come first
                            return False  # the rest is not worth the wait
        except ReplyCut:  # the end is missing
            cut, waiting = True, ""  # the line that was being written says nothing certain
            if not seen:  # not one finished point
                raise LLMUnavailableError("the reply was cut before its first point", "The model used up its whole length without an answer. Please ask again, or ask a shorter question.") from None  # not the same as "not in the book"
        waiting = heading + waiting.strip() if _words(waiting) or _SOURCE.search(waiting) else ""  # the last part may have its heading before it
        if not seen and _refuses(waiting):  # the whole reply is a refusal
            yield REFUSAL_SENTENCE  # in the usual words
        elif waiting.strip() and _words(waiting) not in seen and not (_ITEM.match(waiting) and written == MOST_POINTS):  # the last line has no line break after it
            if not seen and not _ITEM.match(waiting) and not _SOURCE.search(waiting):  # no point came at all
                yield from held  # then these lines are the reply
            yield name_numbers(waiting.strip(), hits)  # finish with it
        elif not seen:  # nothing but such lines
            yield from held  # better than nothing
        if cut:  # the reader has to know
            yield CUT  # after the last finished line
        return False  # nothing was repeated
