"""Explains in plain words what the app does with each question, in the terminal and in a file.

Every agent reports here. The file stays on this computer. Nothing is written until open_log is called.
"""
import logging  # writes to the terminal and the file
import sys  # the terminal
import time  # how long each step takes
from logging.handlers import RotatingFileHandler  # starts a new file when one is full
from pathlib import Path  # location of the file

LOG = logging.getLogger("ramayana_rag.questions")  # used by this file only
LOG.propagate = False  # not repeated by other loggers
LOG.setLevel(logging.INFO)  # everything that is reported
LARGEST_FILE = 1_000_000  # bytes, some hundred questions
OLD_FILES = 3  # full files that are kept
INDENT = " " * 11  # further lines stand below the text of the first
WIDTH = 78  # length of the line above a question


class _Clock:  # times of the present question; the app answers one at a time
    """Knows when the question and its steps began."""

    def __init__(self) -> None:  # before the first question
        """Start at zero."""
        self.began = self.last = time.monotonic()  # question and latest step
        self.steps: list[tuple[str, float]] = []  # name and seconds of finished steps

    def restart(self) -> None:  # a new question
        """Forget the times of the last question."""
        self.__init__()  # everything new

    def finish(self, name: str) -> None:  # a step is done
        """Note how long the step took."""
        now = time.monotonic()  # this moment
        self.steps.append((name, now - self.last))  # since the step before it
        self.last = now  # the next one starts here


_clock = _Clock()  # one is enough, see above


def open_log(path: Path | None) -> None:  # called once, when the engine starts
    """Send the reports to the terminal and to the file; None switches them off."""
    for handler in list(LOG.handlers):  # from an earlier call
        LOG.removeHandler(handler)  # no line twice
        handler.close()  # give the file back
    if path is None:  # not wanted
        return  # stay silent
    Path(path).parent.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
    for handler in (logging.StreamHandler(sys.stdout), RotatingFileHandler(path, maxBytes=LARGEST_FILE, backupCount=OLD_FILES, encoding="utf-8")):  # both places
        handler.setFormatter(logging.Formatter("%(message)s"))  # the text alone
        LOG.addHandler(handler)  # use it


def begin(question: str, kanda: str | None, quick: bool, model: str = "") -> None:  # before anything else
    """Report a new question and start its clock."""
    _clock.restart()  # times count from now
    LOG.info("\n%s\nQUESTION  %s\n%s%s, %s%s, asked at %s", "=" * WIDTH, " ".join(question.split()), " " * 10, f"only {kanda}" if kanda else "all books", "Quick answer" if quick else "full answer", f", written by {model}" if model else "", time.strftime("%Y-%m-%d %H:%M:%S"))  # what was asked, and how


def step(name: str, text: str, *more: str) -> None:  # a finished step
    """Report a step with what came out of it; further lines explain it."""
    _clock.finish(name)  # how long it took
    LOG.info("%7.1f s  %s: %s%s", time.monotonic() - _clock.began, name.upper(), text, "".join(f"\n{INDENT}{line}" for line in more))  # time since the question


def note(text: str) -> None:  # something worth knowing
    """Report a remark that belongs to the step before it."""
    LOG.info("%s! %s", INDENT, text)  # marked


def end(result: str) -> None:  # the question is done
    """Report the result, the whole time and the slowest step."""
    total = time.monotonic() - _clock.began  # since the question
    slowest = max(_clock.steps, key=lambda item: item[1], default=None)  # what took longest
    LOG.info("%7.1f s  DONE: %s%s", total, result, f" Longest step: {slowest[0].lower()}, {slowest[1]:.0f} s." if slowest and slowest[1] >= 1 else "")  # one line


def problem(text: str) -> None:  # the question failed
    """Report why there is no answer."""
    LOG.info("%7.1f s  PROBLEM: %s", time.monotonic() - _clock.began, text)  # with the time it happened
