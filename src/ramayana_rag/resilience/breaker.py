"""Circuit breaker: after several failures in a row a service is left alone for a while, and then tried again with a single request.

Without it every visitor would wait for a service that is down, and the service could not recover under all the requests.
"""
import logging  # says when it opens and closes
import threading  # several visitors at once
import time  # a clock that never goes back
from typing import Callable  # type of the clock

LOGGER = logging.getLogger("ramayana_rag.security")  # the journal of the app
CLOSED, OPEN, TRYING = "closed", "open", "trying"  # normal, left alone, and one request on the way


class CircuitBreaker:  # one for each service
    """Decides whether a service may be asked."""

    def __init__(self, name: str, failures: int = 3, pause: float = 30.0, clock: Callable[[], float] = time.monotonic) -> None:  # the clock can be replaced in tests
        """Open after so many failures in a row, for so many seconds."""
        self.name, self._most, self._pause, self._clock = name, failures, pause, clock  # the rule
        self._lock = threading.Lock()  # one after the other
        self.state, self._failed, self._opened, self.reason = CLOSED, 0, 0.0, ""  # all is well

    def wait(self) -> float:  # asked before every request
        """Return 0 when the service may be asked, otherwise the seconds until it may; after the pause only one request goes through."""
        with self._lock:  # nobody slips in between
            if self.state == CLOSED:  # normal
                return 0.0  # go on
            left = self._opened + self._pause - self._clock()  # of the pause
            if left > 0 or self.state == TRYING and left > -self._pause:  # too early, or somebody is trying; a trial that never came back does not count for ever
                return max(left, 1.0)  # not now
            self.state, self._opened = TRYING, self._clock() - self._pause  # this one is the trial
            return 0.0  # go and see

    def good(self) -> None:  # the service has answered
        """Close the breaker."""
        with self._lock:  # as above
            if self.state != CLOSED:  # it had been open
                LOGGER.warning("circuit breaker %s: closed, the service answers again", self.name)  # worth knowing
            self.state, self._failed, self.reason = CLOSED, 0, ""  # forget everything

    def bad(self, reason: str = "") -> None:  # the service has failed
        """Count a failure, and open the breaker when there were too many, or when the trial failed."""
        with self._lock:  # as above
            self._failed, self.reason = self._failed + 1, reason or self.reason  # one more
            if self.state == TRYING or self._failed >= self._most:  # enough
                if self.state != OPEN:  # not known yet
                    LOGGER.warning("circuit breaker %s: open for %.0f s after %d failures", self.name, self._pause, self._failed)  # worth knowing
                self.state, self._opened = OPEN, self._clock()  # leave it alone

    def undecided(self) -> None:  # the reader left before the service had answered
        """End a trial that says nothing about the service; the next request is the trial."""
        with self._lock:  # as above
            if self.state == TRYING:  # it was one
                self.state = OPEN  # the pause is over already, so the next one may go
