"""The checking agent: compares every source and quotation with the book. It uses no language model."""
import re  # wording of refusals
from dataclasses import dataclass, field  # the result of a check

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.agents.feeling import feelings_in, shows_feeling  # is a feeling in the book
from ramayana_rag.reasoning import citations  # exact comparisons
from ramayana_rag.reasoning.prompts import REFUSAL_SENTENCE, THOUGHTFUL_PARTS  # the usual refusal, and the headings of an explanation

_REFUSAL = re.compile(r"does not cover|not covered|not (?:found )?in the text", re.IGNORECASE)  # wording that marks a refusal
_NO_INFORMATION = re.compile(r"do(?:es)? not (?:contain|provide|include|mention)", re.IGNORECASE)  # other ways a model says so; trusted only when nothing is cited


FEELINGS_PART = THOUGHTFUL_PARTS[0]  # the story, in which feelings are most easily invented
_FEELS = re.compile(r"\b(?:feel(?:s|ings?)?|felt)\b", re.IGNORECASE)  # says so directly
_SOURCED = THOUGHTFUL_PARTS[:2]  # parts that are worth nothing without a source
_POINT = re.compile(r"\s*\d+[.)]\s+")  # the start of a fact


@dataclass  # filled while the text is checked
class Checked:  # the result of one check
    """The text that stands, and everything that had to go."""

    text: str = ""  # what may be shown
    removed: list[str] = field(default_factory=list)  # sources that were not among the passages
    invented: list[str] = field(default_factory=list)  # quotations that are not in the book
    strays: list[str] = field(default_factory=list)  # sentences of the story that rest on no fact
    unfelt: list[str] = field(default_factory=list)  # feelings without a sign in the book
    unsourced: list[str] = field(default_factory=list)  # lines without a source


class CheckerAgent:  # one job: nothing invented gets through
    """Removes sources that were not read, corrects misplaced ones, and drops lines with invented quotations."""

    def declines(self, board: Board) -> bool:  # is there an answer at all
        """Return True for a short text that says the passages do not hold the answer."""
        uncited = "[" not in board.draft and "\u3010" not in board.draft  # it points at no passage
        bare = " ".join(re.sub(r"[\[\u3010][^\]\u3011]*[\]\u3011]|^\s*\d+[.)]|[*#]", " ", board.draft).split()).strip(" .")  # its words alone
        if bare.lower() == REFUSAL_SENTENCE.lower().strip(" ."):  # nothing but the refusal, even when a passage is named beside it
            return True  # no answer
        return uncited and bool((len(board.draft) <= 200 and _REFUSAL.search(board.draft)) or (len(board.draft) <= 400 and _NO_INFORMATION.search(board.draft)))  # an answer with a source may hold such words too

    def preview(self, board: Board) -> str:  # after every line
        """Return the text so far as it may be shown."""
        return "" if self.declines(board) else self._check(board).text  # checked like the final text

    def run(self, board: Board) -> None:  # when the writer is done
        """Write the checked text and what had to go to the board."""
        found = self._check(board)  # the whole answer
        board.text, removed, invented = found.text, found.removed, found.invented  # what stands, and what does not
        if removed:  # some sources were invented
            board.trace.append(f"checker: unknown sources removed: {removed}")  # for the page
        if invented:  # some quotation is not word for word
            board.trace.append(f"checker: quotations not found: {invented}")  # for the page
            board.missing = " ".join(filter(None, [board.missing, "Unsupported quotes removed: " + "; ".join(invented)]))  # told to the reader, after what the writer had to say
        self._report(board, found.strays, "sentences of the story without a fact", "sentence{s} of the story taken out, because no fact above rests on the same paragraph")  # something else was brought in
        self._report(board, found.unfelt, "feelings without a sign in the book", "feeling{s} taken out, because the cited paragraph shows none")  # some were invented
        self._report(board, found.unsourced, "lines without a source", "line{s} taken out, because no paragraph of the book is named for it")  # nobody could check them
        question_log.step("Checker", "every source exists and every quotation is in the book" if not removed and not invented else "something was removed", *(f"- source that was not among the passages: {tag}" for tag in removed), *(f"- quotation that is not in the book: {quote}" for quote in invented))  # the verdict

    @staticmethod  # needs no instance state
    def cited(board: Board) -> list[str]:  # for the page
        """Return the sources of the checked text in order."""
        return citations.extract_citations(board.text)  # from its tags

    @staticmethod  # needs no instance state
    def _report(board: Board, lines: list[str], short: str, long: str) -> None:  # the same for every kind of finding
        """Say on the page how many lines had to go, and in the terminal which ones."""
        if lines:  # otherwise there is nothing to say
            board.trace.append(f"checker: {len(lines)} {short} taken out")  # for the page
            question_log.step("Checker", f"{len(lines)} {long.format(s='s' if len(lines) > 1 else '')}", *(f"- {line[:140]}" for line in lines))  # which ones

    @staticmethod  # needs no instance state
    def _check(board: Board) -> Checked:  # every comparison
        """Return the text without anything the book does not support, and what had to go."""
        known = {f"{hit.kanda} {hit.sarga}:{number}" for hit in board.checks for number in range(hit.para_start, hit.para_end + 1)}  # every paragraph that was read
        checked = citations.drop_unknown(board.draft, known)  # sources first
        found, lines, number = Checked(removed=checked.removed), [], 0  # what had to go, parts that stand, and facts counted
        settled = []  # heading, text after the quotations were checked
        for line in checked.text.splitlines():  # each part on its own, so that its heading stays when its first sentence has to go
            heading, colon, rest = line.partition(":")  # perhaps a heading
            part = heading.strip(" *#") if board.thoughtful and colon and heading.strip(" *#") in THOUGHTFUL_PARTS else ""  # one of the parts, or a point
            kept, wrong = (rest.strip(), []) if part and part not in _SOURCED else citations.drop_unquoted(rest.strip() if part else line, board.checks)  # a scene from today or a question may hold words that are not from the book
            found.invented += wrong  # for the report
            if not part and line.strip() and not citations.extract_citations(line):  # such as "Step 2", or a claim without a source
                found.unsourced.append(line.strip())  # it says nothing that can be checked
            settled.append((part, kept))  # for the second look
        facts = CheckerAgent._facts(checked.text) | CheckerAgent._facts("\n".join(kept for part, kept in settled if not part))  # places as they were written and as they were corrected
        for part, kept in settled:  # now that the places of the facts are known
            if part in _SOURCED:  # told from the facts
                told = [sentence.strip() for sentence in citations.sentences(kept)]  # one after the other
                found.strays += [sentence for sentence in told if not CheckerAgent._founded(sentence, facts)]  # from another event
                told = [sentence for sentence in told if CheckerAgent._founded(sentence, facts)]  # the rest
                if part == FEELINGS_PART:  # each feeling needs a sign in the book
                    found.unfelt += [sentence for sentence in told if citations.extract_citations(sentence) and not CheckerAgent._felt(sentence, board.checks)]  # invented ones
                    told = [sentence for sentence in told if CheckerAgent._felt(sentence, board.checks)]  # the others stay
                kept = " ".join(told)  # what is left of the part
            if (not part or part in _SOURCED) and not citations.extract_citations(kept):  # such as "The passages do not say"
                continue  # nothing of the book is left in it
            if not part and _POINT.match(kept):  # a fact
                number += 1  # counted again, because one may have gone
                kept = _POINT.sub(f"{number}. ", kept, count=1)  # without a gap
            if kept.strip():  # something is left
                lines.append(f"{part}: {kept}" if part else kept)  # with its heading
        found.text = "\n".join(lines)  # put together again
        return found  # the text and the report

    @staticmethod  # needs no instance state
    def _facts(text: str) -> set[str]:  # paragraphs behind the facts
        """Return the places cited in the numbered facts of an answer."""
        return {place for line in text.splitlines() if _POINT.match(line) for place in citations.extract_citations(line)}  # each once

    @staticmethod  # needs no instance state
    def _founded(sentence: str, facts: set[str]) -> bool:  # one sentence of the story
        """Return False when a sentence cites only paragraphs on which no fact rests, because it may tell of another event."""
        cited = citations.extract_citations(sentence)  # its sources
        return not facts or not cited or bool(facts.intersection(cited))  # nothing to compare, or a common paragraph

    @staticmethod  # needs no instance state
    def _felt(sentence: str, hits) -> bool:  # one sentence of the part about feelings
        """Return False when a sentence claims a feeling and none of its cited paragraphs gives a sign of one."""
        if not (_FEELS.search(sentence) or feelings_in(sentence)):  # it tells what happens
            return True  # nothing to compare
        tags = [tag.rpartition(":") for tag in citations.extract_citations(sentence)]  # chapter and paragraph
        return any(shows_feeling(hit.text) for hit in hits for place, _, number in tags if place == f"{hit.kanda} {hit.sarga}" and hit.para_start <= int(number.split("-")[0]) <= hit.para_end)  # one sign is enough
