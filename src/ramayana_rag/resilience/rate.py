"""Rate limiter: so many events in so many seconds for each visitor.

Used by the page: for questions, clicks, wrong access codes and connections.
"""
import threading  # several visitors at once
import time  # a clock that never goes back
from collections import OrderedDict, deque  # visitors in order of use, and their latest events
from typing import Callable  # type of the clock

MOST_KEYS = 10_000  # visitors remembered; inventing addresses must not fill the memory


class RateLimiter:  # one for each kind of event
    """Counts the events of every key in a window that slides along with the time."""

    def __init__(self, most: int, seconds: float, clock: Callable[[], float] = time.monotonic) -> None:  # the clock can be replaced in tests
        """Allow so many events in so many seconds."""
        self._most, self._seconds, self._clock = most, seconds, clock  # the rule
        self._events: OrderedDict[str, deque[float]] = OrderedDict()  # times by key, the latest visitor last
        self._lock = threading.Lock()  # one after the other

    def wait(self, key: str) -> float:  # asked before every event
        """Count an event and return 0 when it is allowed; otherwise count nothing and return the seconds until the next one is."""
        with self._lock:  # nobody slips in between
            now = self._clock()  # this moment
            times = self._events.setdefault(key, deque())  # what this key did
            self._events.move_to_end(key)  # seen just now
            while times and times[0] <= now - self._seconds:  # too old to count
                times.popleft()  # forget it
            while len(self._events) > MOST_KEYS:  # too many visitors
                self._events.popitem(last=False)  # the one not seen for longest
            if len(times) >= self._most:  # used up
                return max(times[0] + self._seconds - now, 0.001)  # until the oldest is forgotten
            times.append(now)  # counted
            return 0.0  # go on
