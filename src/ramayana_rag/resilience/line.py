"""The waiting line: questions are answered in the order they arrive, and only so many may wait.

In the engine: there is one graphics chip, so one question is answered at a time. A line that is full says so at once, instead of letting everybody wait for ever.
"""
import threading  # every question has a thread of its own


class Place:  # one question in the line
    """A place in the line; it is given back when the question is answered or given up."""


class WaitingLine:  # one for the engine
    """Knows who is next."""

    def __init__(self, most: int) -> None:  # injected
        """Let so many questions be in the app at the same time, the one being answered included."""
        self._most = most  # longest line
        self._places: list[Place] = []  # the first one is being answered
        self._changed = threading.Condition()  # wakes everybody when somebody leaves

    def join(self) -> Place | None:  # a question arrives
        """Return a place at the end of the line, or None when the line is full."""
        with self._changed:  # one after the other
            if len(self._places) >= self._most:  # full
                return None  # come back later
            place = Place()  # a new one
            self._places.append(place)  # at the end
            return place  # to be given back

    def ahead(self, place: Place, seconds: float = 0.0) -> int:  # asked again and again
        """Return how many questions come before this one, waiting at most so many seconds for a change."""
        with self._changed:  # as above
            before = self._places.index(place)  # now
            if before and seconds:  # not yet our turn
                self._changed.wait_for(lambda: self._places.index(place) != before, seconds)  # somebody leaves, or the time is over
            return self._places.index(place)  # zero means: go

    def leave(self, place: Place) -> None:  # answered, stopped or failed
        """Give the place back; doing so twice is harmless."""
        with self._changed:  # as above
            if place in self._places:  # not given back yet
                self._places.remove(place)  # everybody behind moves up
                self._changed.notify_all()  # and looks again

    def __len__(self) -> int:  # for the status
        """Return how many questions are in the app."""
        with self._changed:  # as above
            return len(self._places)  # the one being answered included
