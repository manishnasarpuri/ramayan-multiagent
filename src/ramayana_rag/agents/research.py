"""The research agent: finds the paragraphs that answer a question. It uses no language model.

The searches for the sides of a question run in parallel.
"""
from concurrent.futures import ThreadPoolExecutor  # several searches at once

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.retrieval.hierarchical import HierarchicalSearch, Look, in_turn  # the three levels of the book
from ramayana_rag.retrieval.parts import divide, without_place  # one search for each side of a question, and one without the place

SHOWN = 5  # best chapters named in the report


class ResearchAgent:  # one job: finding
    """Searches the chapters first, then inside them, and fills the board with paragraphs."""

    def __init__(self, search: HierarchicalSearch) -> None:  # injected
        """Keep the search."""
        self._search = search  # knows the book

    def run(self, board: Board) -> None:  # called once for each question
        """Search for the question and each side of it, and collect what will be read."""
        short = without_place(board.question)  # nothing in most questions
        board.sides = divide(board.question)  # by rules; the writer is told about them too
        board.parts = [short, *divide(short)] if short else board.sides  # the question itself is always searched as well, with its place
        question_log.step("Research: plan", f"{1 + len(board.parts)} searches in parallel" if board.parts else "one search, because the question has one subject", *(f"- {part}" for part in board.parts))  # what will be searched
        self._fill(board, self._looks(board))  # first round

    def look_again(self, board: Board, missing: list[str]) -> None:  # asked by the coverage agent
        """Search once more for names that the paragraphs do not mention."""
        extra = [f"{name}: {board.question}" for name in missing]  # the name first
        board.parts = [*board.parts, *extra]  # searched from now on
        self._fill(board, self._looks(board))  # with everything found so far

    def covers(self, board: Board, evidence: list) -> bool:  # for follow-up questions
        """Return True when paragraphs read earlier are what a new search would find first."""
        return self._search.covers(board.question, evidence, board.kanda)  # the search knows

    def _looks(self, board: Board) -> list[Look]:  # one for each search
        """Search from the chapters down, for the question and its sides."""
        queries = [board.question, *board.parts]  # the question first
        with ThreadPoolExecutor(len(queries)) as searches:  # one worker for each
            return list(searches.map(lambda query: self._search.look(query, board.kanda), queries))  # in the same order

    def _fill(self, board: Board, looks: list[Look]) -> None:  # writes to the board
        """Collect paragraphs, or facts for a quick answer, and report where they come from."""
        board.rounds += 1  # one more
        places = in_turn([look.chapters for look in looks])  # best of every search
        question_log.step("Research: chapters", f"{len(places)} chapters may fit; the best ones are", *(f"- {self._search.name(place)}" for place in places[:SHOWN]))  # upper level
        if board.quick:  # facts are enough
            board.evidence, board.book = self._search.collect_notes(looks)  # with the text behind them
        else:  # the book itself
            board.evidence = self._search.collect(looks)  # lowest level
        words = sum(len(hit.text.split()) for hit in board.evidence)  # size of the prompt
        read = list(dict.fromkeys(f"{hit.kanda} {hit.sarga}" for hit in board.evidence))  # chapters in the prompt
        counts = [sum(f"{hit.kanda} {hit.sarga}" == place for hit in board.evidence) for place in read]  # pieces of each
        kind = "facts" if board.quick else "paragraphs"  # what will be read
        question_log.step("Research: reading list", f"{len(board.evidence)} {kind}, {words:,} words, from {len(read)} chapters", *(f"- {self._search.name(place)}: {count}{'' if board.quick else f' of {self._search.size(place)}'} {kind}" for place, count in zip(read, counts)))  # lower levels
        board.trace.append(f"research, round {board.rounds}: {len(looks)} searches, {len(board.evidence)} {kind} from {len(read)} chapters")  # for the page
