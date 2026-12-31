"""The writing agent: reads the paragraphs and writes the answer. This is the one call of the language model that every new question needs."""
from typing import Iterator  # return type

from ramayana_rag import question_log  # explains what happens
from ramayana_rag.agents.board import Board  # shared results
from ramayana_rag.reasoning.answerer import CUT, START_AGAIN, Answerer  # writes line by line

SHORTENED = "The answer reached its greatest length, so its end is missing."  # shown below the answer


class WriterAgent:  # one job: writing
    """Turns the paragraphs on the board into points with sources."""

    def __init__(self, answerer: Answerer) -> None:  # injected
        """Keep the part that talks to the model."""
        self._answerer = answerer  # one streamed call

    def run(self, board: Board) -> Iterator[bool]:  # while it is being written
        """Write to the board and yield after every line: True for a new line, False when the text starts again."""
        started = False  # nothing written yet
        for line in self._answerer.lines(board.question, board.evidence, board.thoughtful, board.feelings, board.sides, board.teachings):  # as each is finished
            if line is START_AGAIN:  # the model had begun to repeat itself
                board.trace.append("writer: repeated points, written again")  # for the page
                question_log.note("The model began to repeat itself. What it wrote is thrown away, and it writes once more with a penalty for repeating.")  # why it takes longer
                board.draft = ""  # forget the first try
                yield False  # what was shown does not count
                continue  # wait for the second try
            if line is CUT:  # the model was stopped before it was finished
                board.missing = SHORTENED  # the reader has to know
                board.trace.append("writer: stopped at the greatest length")  # for the page
                question_log.note("The model reached its greatest length. The unfinished last line is left out.")  # for the terminal
                continue  # what was written stands
            board.draft = f"{board.draft}\n{line}" if board.draft else line  # the answer so far
            if not started:  # reading is over
                question_log.step("Writer: read", f"The model has read the {'facts' if board.quick else 'paragraphs'} and written the first line")  # the longest wait
                started = True  # only once
            yield True  # something new
        lines = len(board.draft.splitlines())  # how many points
        question_log.step("Writer: write", f"{lines} line{'s' if lines != 1 else ''} written{', as an explanation' if board.thoughtful else ''}")  # the model is done
