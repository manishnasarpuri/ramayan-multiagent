"""The journal of security events: who came in, who was refused, what was limited. Questions, codes and answers are never written.

Used only when the app is on the internet.
"""
import logging  # writes to the terminal and the file
import re  # takes line breaks out
import sys  # the terminal of the host
from logging.handlers import RotatingFileHandler  # starts a new file when one is full
from pathlib import Path  # location of the file

from ramayana_rag.resilience.rate import RateLimiter  # a flood must not fill the journal

LOGGER = logging.getLogger("ramayana_rag.security")  # shared with the circuit breakers
SAME = RateLimiter(5, 60)  # the same line at most so often in a minute


def open_journal(path: Path) -> None:  # called once by the page and once by the engine
    """Write events to the terminal, where a host collects them, and to a file."""
    if LOGGER.handlers:  # it is open
        return  # no line twice
    LOGGER.setLevel(logging.INFO)  # everything
    LOGGER.propagate = False  # not repeated elsewhere
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]  # always
    try:  # the disk may be read-only
        Path(path).parent.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
        handlers.append(RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"))  # at most 4 MB
    except OSError:  # then only the terminal
        pass  # the app must not stop for this
    for handler in handlers:  # both places
        handler.setFormatter(logging.Formatter("%(asctime)s SECURITY %(message)s"))  # with the time
        LOGGER.addHandler(handler)  # use it


def note(event: str, **details: object) -> None:  # one event
    """Write an event with its details on one line."""
    line = event + "".join(f" {name}={re.sub(r'[^ -~]', '?', str(value))[:80]!r}" for name, value in details.items())  # a sender cannot make up lines of their own
    if not SAME.wait(line):  # not said again and again
        LOGGER.info("%s", line)  # one line
