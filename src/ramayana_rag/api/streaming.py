"""Formats Server-Sent Events frames and keeps the work for one reply on one thread.

Stage 2 of 9: carries progress and answer points back to the page during stages 3 to 8.
"""
import json  # encodes the data payload
import queue  # hands items from the working thread to the reply
import threading  # runs the work apart from the reply
from typing import Iterable, Iterator  # types of the helper


def format_event(name: str, data) -> str:  # one frame
    """Return one SSE frame: an event line, a JSON data line and a blank line."""
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"  # keep diacritics readable


def on_one_thread(items: Iterable) -> Iterator:  # the web server may read a reply from a different thread each time
    """Yield the items while a single thread produces them, so a lock taken by the producer is released where it was taken."""
    ready: queue.Queue = queue.Queue()  # finished items, then a closing mark
    done = object()  # the closing mark
    left = threading.Event()  # set when nobody reads any more

    def work() -> None:  # runs on the new thread
        """Produce every item, or stop early when the reader has left."""
        try:  # the mark must follow even after a failure
            for item in items:  # the producer runs only here
                ready.put(item)  # hand it over
                if left.is_set():  # the page was closed
                    break  # do not start the next step
        finally:  # always
            getattr(items, "close", lambda: None)()  # let the producer release its lock on this thread
            ready.put(done)  # no more items

    threading.Thread(target=work, daemon=True).start()  # begin
    try:  # notice when the reader leaves
        while (item := ready.get()) is not done:  # wait for the next item
            yield item  # pass it on
    finally:  # finished or abandoned
        left.set()  # tell the producer
