"""The orchestrator: sends a question from one agent to the next.

Order: picture (only when there is one), research, coverage, feeling and wisdom at the same time, perhaps research again, then the writer, with the checker and the critic working along.
A new question in words needs one call of the language model, by the writer. A picture needs one more.
"""
from concurrent.futures import ThreadPoolExecutor  # agents that work at the same time
from typing import Callable, Iterator  # types of the streaming methods

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.agents.checker import CheckerAgent  # compares with the book
from ramayana_rag.agents.coverage import CoverageAgent  # finds gaps
from ramayana_rag.agents.critic import CriticAgent  # checks who says what
from ramayana_rag.agents.feeling import FeelingAgent  # finds moving paragraphs
from ramayana_rag.agents.picture import PictureAgent, Seen  # looks at pictures
from ramayana_rag.agents.research import ResearchAgent  # finds paragraphs
from ramayana_rag.agents.wisdom import WisdomAgent  # finds teachings
from ramayana_rag.agents.writer import WriterAgent  # writes the answer
from ramayana_rag.domain.models import Answer, Hit  # result and paragraphs
from ramayana_rag.reasoning.prompts import REFUSAL_SENTENCE  # the refusal wording

EMPTY_REPLY = "Please type a question about the Ramayana."  # shown for a blank question
NOT_IN_TEXT = "The text does not cover this question, so there is nothing to cite."  # shown when nothing was found
MOST_ROUNDS = 2  # the research agent may be sent back once


class Orchestrator:  # the orchestrator
    """Knows the order of the agents and nothing about how they work."""

    def __init__(self, research: ResearchAgent, coverage: CoverageAgent, writer: WriterAgent, checker: CheckerAgent, picture: PictureAgent, feeling: FeelingAgent, critic: CriticAgent, wisdom: WisdomAgent, spell: Callable[[str], str] = str) -> None:  # all injected
        """Keep the agents, and what gives the names in a question their capital letters."""
        self._spell = spell  # the rules of the agents know a name by its capital letter
        self._research, self._coverage, self._writer, self._checker, self._picture, self._feeling, self._critic, self._wisdom = research, coverage, writer, checker, picture, feeling, critic, wisdom  # one job each

    def answer(self, question: str, kanda: str | None = None, thoughtful: bool = False) -> Answer:  # everything at once, for tests
        """Return the final answer without the progress."""
        return [payload for kind, payload in self.stream(question, kanda, thoughtful=thoughtful) if kind == "final"][-1]  # there is always one

    def see(self, picture: str) -> Seen:  # before anything else
        """Return what a picture shows."""
        return self._picture.run(picture)  # one model call

    def stream(self, question: str, kanda: str | None = None, keep: Callable[[list[Hit]], None] | None = None, quick: bool = False, thoughtful: bool = False) -> Iterator[tuple[str, object]]:  # progress, then the answer
        """Yield ("status", text), ("reading", chapters), ("partial", text) and at the end ("final", Answer); keep receives the paragraphs used."""
        if not question.strip():  # nothing to do
            yield "final", Answer(EMPTY_REPLY, [], 0, [], None, ["rejected an empty question"])  # clear message
            return  # done
        board = Board(self._spell(question), kanda, quick, thoughtful)  # empty board
        question_log.step("Orchestrator", f"research, then {'coverage, feeling and wisdom together' if thoughtful else 'coverage'}, then writer ({'a thoughtful explanation' if thoughtful else 'points'}) with checker and critic together")  # the plan
        yield "status", "Searching the chapters"  # tell the caller
        self._research.run(board)  # first round
        missing = self._look_over(board) if board.evidence else []  # is anybody missing
        while missing and board.rounds < MOST_ROUNDS:  # send the research agent back
            yield "status", f"Looking again for {', '.join(missing)}"  # tell the caller
            question_log.step("Orchestrator", f"sends the research agent back for {', '.join(missing)}")  # its decision
            self._research.look_again(board, missing)  # with the names that were missing
            missing = self._look_over(board)  # better now?
        if not board.evidence:  # nothing at all
            yield "final", Answer(NOT_IN_TEXT, [], board.rounds, board.parts, board.question, board.trace)  # no model call is needed
            return  # done
        if keep is not None:  # for follow-up questions
            keep(board.checks)  # text of the book, not facts
        yield from self._write(board)  # the second half

    def _look_over(self, board: Board) -> list[str]:  # up to three agents at the same time
        """Let the coverage agent, and for a thoughtful answer the feeling and wisdom agents, read the paragraphs in parallel; return the missing names."""
        with ThreadPoolExecutor(3) as agents:  # each writes only its own part of the board
            missing = agents.submit(self._coverage.run, board)  # gaps
            if board.thoughtful:  # points need neither feelings nor teachings
                for work in [agents.submit(agent.run, board) for agent in (self._feeling, self._wisdom)]:  # both start at once
                    work.result()  # a failure must not be hidden
            return missing.result()  # when both are done

    def stream_from(self, question: str, evidence: list[Hit], thoughtful: bool = False) -> Iterator[tuple[str, object]]:  # no search
        """Answer from paragraphs that were found earlier, with the same events."""
        board = Board(self._spell(question), thoughtful=thoughtful, evidence=evidence, trace=[f"answered from {len(evidence)} paragraphs already read"])  # no search
        if thoughtful:  # moving paragraphs are marked for every new question
            self._feeling.run(board)  # quick
            self._wisdom.run(board)  # quick as well
        return self._write(board)  # writer and checker only

    def covers(self, question: str, evidence: list[Hit], kanda: str | None = None) -> bool:  # is a search needed
        """Return True when paragraphs found earlier are enough for a new question."""
        return self._research.covers(Board(self._spell(question), kanda), evidence)  # the research agent knows

    def _write(self, board: Board) -> Iterator[tuple[str, object]]:  # writer and checker
        """Let the writer write and the checker check, line by line and at the end."""
        yield "status", "Writing the answer"  # tell the caller
        yield "reading", list(dict.fromkeys(f"{hit.kanda} {hit.sarga}" for hit in board.evidence))  # chapters the writer reads first
        for goes_on in self._writer.run(board):  # after every line
            shown = self._critic.review(self._checker.preview(board))[0] if goes_on else ""  # only what was checked, with the right speakers
            if not goes_on:  # the text starts again
                yield "status", "Writing the answer again"  # replaces what was shown
            elif shown.strip():  # something worth reading
                yield "partial", shown  # let the reader start
        if self._checker.declines(board):  # the writer found no answer
            question_log.note("The model found no answer in the passages. Either the book does not tell it, or the search did not find the place.")  # two possible reasons
            yield "final", Answer(REFUSAL_SENTENCE, [], board.rounds, board.parts, board.question, [*board.trace, "writer declined"])  # without sources
            return  # done
        self._checker.run(board)  # the whole text
        self._critic.run(board)  # and who says what
        cited = list(dict.fromkeys(self._checker.cited(board)))  # each source once
        if not cited:  # nothing stood the check, or nothing that is left can be checked
            yield "final", Answer(REFUSAL_SENTENCE, [], board.rounds, board.parts, board.missing or "no sentence had supported quotes", [*board.trace, "all sentences dropped"])  # say so
            return  # done
        yield "final", Answer(board.text, cited, board.rounds, board.parts, board.missing, board.trace)  # the finished reply
