"""The checking agent: compares every source and quotation with the book. It uses no language model."""
import re  # wording of refusals

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.agents.feeling import feelings_in, shows_feeling  # is a feeling in the book
from ramayana_rag.reasoning import citations  # exact comparisons
from ramayana_rag.reasoning.prompts import THOUGHTFUL_PARTS  # headings of an explanation

_REFUSAL = re.compile(r"does not cover|not covered|not (?:found )?in the text", re.IGNORECASE)  # wording that marks a refusal
_NO_INFORMATION = re.compile(r"do(?:es)? not (?:contain|provide|include|mention)", re.IGNORECASE)  # other ways a model says so; trusted only when nothing is cited


FEELINGS_PART = "What they feel"  # the part in which feelings are most easily invented
_FEELS = re.compile(r"\b(?:feel(?:s|ings?)?|felt)\b", re.IGNORECASE)  # says so directly
_SOURCED = THOUGHTFUL_PARTS[1:5]  # parts that are worth nothing without a source


class CheckerAgent:  # one job: nothing invented gets through
    """Removes sources that were not read, corrects misplaced ones, and drops lines with invented quotations."""

    def declines(self, board: Board) -> bool:  # is there an answer at all
        """Return True for a short text that says the passages do not hold the answer."""
        uncited = "[" not in board.draft and "\u3010" not in board.draft  # it points at no passage
        return bool((len(board.draft) <= 200 and _REFUSAL.search(board.draft)) or (len(board.draft) <= 400 and uncited and _NO_INFORMATION.search(board.draft)))  # plain wording, or other wording without a source

    def preview(self, board: Board) -> str:  # after every line
        """Return the text so far as it may be shown."""
        return "" if self.declines(board) else self._check(board)[0]  # checked like the final text

    def run(self, board: Board) -> None:  # when the writer is done
        """Write the checked text and what had to go to the board."""
        board.text, removed, invented = self._check(board)  # the whole answer
        if removed:  # some sources were invented
            board.trace.append(f"checker: unknown sources removed: {removed}")  # for the page
        if invented:  # some quotation is not word for word
            board.trace.append(f"checker: quotations not found: {invented}")  # for the page
            board.missing = "Unsupported quotes removed: " + "; ".join(invented)  # told to the reader
        unfelt = self._unfelt(board)  # feelings that the book does not show
        if unfelt:  # some were invented
            board.trace.append(f"checker: {len(unfelt)} feelings without a sign in the book taken out")  # for the page
            question_log.step("Checker", f"{len(unfelt)} feeling{'s' if len(unfelt) > 1 else ''} taken out, because the cited paragraph shows none", *(f"- {sentence[:140]}" for sentence in unfelt))  # which ones
        question_log.step("Checker", "every source exists and every quotation is in the book" if not removed and not invented else "something was removed", *(f"- source that was not among the passages: {tag}" for tag in removed), *(f"- quotation that is not in the book: {quote}" for quote in invented))  # the verdict

    @staticmethod  # needs no instance state
    def cited(board: Board) -> list[str]:  # for the page
        """Return the sources of the checked text in order."""
        return citations.extract_citations(board.text)  # from its tags

    @staticmethod  # needs no instance state
    def _check(board: Board) -> tuple[str, list[str], list[str]]:  # both comparisons
        """Return the text without invented sources and quotations, and both lists."""
        known = {f"{hit.kanda} {hit.sarga}:{number}" for hit in board.checks for number in range(hit.para_start, hit.para_end + 1)}  # every paragraph that was read
        checked = citations.drop_unknown(board.draft, known)  # sources first
        if not board.thoughtful:  # a list of points
            text, invented = citations.drop_unquoted(checked.text, board.checks)  # then quotations
            return text, checked.removed, invented  # all three
        lines, invented = [], []  # parts that stand, and quotations that do not
        for line in checked.text.splitlines():  # each part on its own, so that its heading stays when its first sentence has to go
            heading, colon, rest = line.partition(":")  # perhaps a heading
            known = bool(colon) and heading.strip(" *#") in THOUGHTFUL_PARTS  # one of the parts
            kept, wrong = citations.drop_unquoted(rest.strip() if known else line, board.checks)  # its sentences
            invented += wrong  # for the report
            if known and heading.strip(" *#") == FEELINGS_PART:  # each feeling needs a sign in the book
                kept = " ".join(sentence.strip() for sentence in citations.sentences(kept) if CheckerAgent._felt(sentence, board.checks))  # the others go
            if known and heading.strip(" *#") in _SOURCED and not citations.extract_citations(kept):  # such as "The passages do not say"
                continue  # an empty part is left out
            if kept.strip():  # something is left
                lines.append(f"{heading.strip(' *#')}: {kept}" if known else kept)  # with its heading
        return "\n".join(lines), checked.removed, invented  # all three

    @staticmethod  # needs no instance state
    def _felt(sentence: str, hits) -> bool:  # one sentence of the part about feelings
        """Return False when a sentence claims a feeling and none of its cited paragraphs gives a sign of one."""
        if not (_FEELS.search(sentence) or feelings_in(sentence)):  # it tells what happens
            return True  # nothing to compare
        tags = [tag.rpartition(":") for tag in citations.extract_citations(sentence)]  # chapter and paragraph
        return any(shows_feeling(hit.text) for hit in hits for place, _, number in tags if place == f"{hit.kanda} {hit.sarga}" and hit.para_start <= int(number.split("-")[0]) <= hit.para_end)  # one sign is enough

    @staticmethod  # needs no instance state
    def _unfelt(board: Board) -> list[str]:  # for the report
        """Return the sentences about feelings that were taken out."""
        part = next((line for line in board.draft.splitlines() if board.thoughtful and line.strip(" *#").startswith(FEELINGS_PART)), "")  # as it was written
        return [sentence.strip() for sentence in citations.sentences(part.partition(":")[2]) if citations.extract_citations(sentence) and not CheckerAgent._felt(sentence, board.checks)]  # without a sign
