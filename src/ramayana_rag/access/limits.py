"""Limits for every person: so many questions a day, and one at a time.

Before the engine: nobody can use up the free hours or keep the others waiting.
"""
import json  # the counts are kept in a file
import logging  # a disk that is full
import math  # whole seconds for the reader
import os  # exchanges a file in one step
import threading  # several visitors at once
from contextlib import contextmanager  # gives the turn back in every case
from datetime import date  # counts begin anew every day
from pathlib import Path  # location of the file
from typing import Callable, Iterator  # type of the calendar and of the turn

from ramayana_rag.resilience.rate import RateLimiter  # so many in a minute


class Refused(Exception):  # told to the reader
    """The question may not be asked now; the message says why."""


class Limits:  # one for the whole page
    """Counts the questions of every person, also over a restart."""

    def __init__(self, file: Path, daily: int, total: int = 10 ** 9, pace: RateLimiter | None = None, today: Callable[[], date] = date.today) -> None:  # injected
        """Keep the place of the counts and the limits, for one person and for all together."""
        self._file, self._daily, self._total, self._today = Path(file), daily, total, today  # a calendar can be replaced in tests
        self._pace = pace  # how quickly one person may ask
        self._busy: set[str] = set()  # who has a question running
        self._day, self._asked = "", {}  # counts in memory, so that a full or damaged disk opens no door
        self._lock = threading.Lock()  # counts change one after the other

    def _counts(self) -> dict[str, int]:  # of today
        """Return the questions asked today by fingerprint; the file is read only once a day, after a start."""
        if self._day != self._today().isoformat():  # a new day, or a new start
            self._day, self._asked = self._today().isoformat(), self._saved()  # from now on in memory
        return self._asked  # changed by turn

    def _saved(self) -> dict[str, int]:  # after a start
        """Return the counts of today from the file; an unreadable file counts as empty."""
        try:  # there may be none yet
            kept = json.loads(self._file.read_text(encoding="utf-8"))  # day and counts
            return {str(person): int(count) for person, count in kept["counts"].items()} if kept["day"] == self._today().isoformat() else {}  # yesterday does not matter
        except (OSError, ValueError, KeyError, TypeError, AttributeError):  # missing or damaged
            return {}  # start anew

    def _save(self) -> None:  # with the lock held
        """Write the counts beside the old ones and exchange them in one step, so that there is never half a file."""
        try:  # the disk may be full
            self._file.parent.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
            new = self._file.with_suffix(".new")  # beside it
            new.write_text(json.dumps({"day": self._day, "counts": self._asked}), encoding="utf-8")  # complete
            os.replace(new, self._file)  # in one step
        except OSError as error:  # the counts in memory still hold
            logging.getLogger(__name__).warning("the counts could not be saved: %s", error)  # for the owner

    def left(self, person: str) -> int:  # for the sidebar
        """Return how many questions a person may still ask today."""
        return max(self._daily - self._counts().get(person, 0), 0)  # never below zero

    @contextmanager  # used with "with"
    def turn(self, person: str) -> Iterator[None]:  # around one question
        """Count a question and hold the person's only turn while it is answered; raise Refused when there is none."""
        with self._lock:  # nobody slips in between
            counts = self._counts()  # until now
            if person in self._busy:  # in another tab
                raise Refused("Your last question is still being answered, perhaps in another tab. Please wait until it is finished.")  # why
            if counts.get(person, 0) >= self._daily:  # used up
                raise Refused(f"You have asked your {self._daily} questions for today. Please come back tomorrow.")  # when
            if sum(counts.values()) >= self._total:  # by all together
                raise Refused("All questions for today have been used. Please come back tomorrow.")  # when
            left = self._pace.wait(person) if self._pace else 0  # zero means go
            if left:  # too quick
                raise Refused(f"That was very quick. Please wait {math.ceil(left)} seconds before the next question.")  # how long
            counts[person] = counts.get(person, 0) + 1  # also when it is stopped, because the work has begun
            self._save()  # for a restart
            self._busy.add(person)  # from now on
        try:  # the reader may stop or leave
            yield  # the question is answered
        finally:  # in every case
            with self._lock:  # as above
                self._busy.discard(person)  # free again
