"""Splits a reply that arrives in pieces into lines.

Used for everything that is sent line by line. The usual ways also split at rare signs inside a text, and what is left cannot be read.
"""
from typing import Iterable, Iterator  # types of the pieces and lines


def whole_lines(pieces: Iterable[str]) -> Iterator[str]:  # pure function
    """Yield every line without its line break as soon as it is complete; only a real line break ends a line."""
    waiting = ""  # the beginning of the next line
    for piece in pieces:  # cut anywhere
        *finished, waiting = (waiting + piece).split("\n")  # whole lines, and the rest
        yield from (line.removesuffix("\r") for line in finished)  # some servers end a line with two signs
    if waiting:  # the last line may have no line break
        yield waiting.removesuffix("\r")  # it counts too
