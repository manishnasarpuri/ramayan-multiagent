"""Formats Server-Sent Events frames and keeps the work for one reply on one thread.

In the engine: carries progress and the growing answer back to the page.
"""
import asyncio  # waits for the work without blocking the web server
import json  # encodes the data payload
import threading  # runs the work apart from the reply
from typing import AsyncIterator, Iterable  # types of the helper

from ramayana_rag.llm.errors import Stopped  # the end of a stopped question
from ramayana_rag.llm.stopping import StopSignal, listening_to  # stops the model when the reader leaves


def format_event(name: str, data) -> str:  # one frame
    """Return one SSE frame: an event line, a JSON data line and a blank line."""
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"  # every special sign is written as a code, because some of them would end the line


async def on_one_thread(items: Iterable, sign: object = None, every: float = 0.5) -> AsyncIterator:  # used for every answer
    """Yield the items while a single thread produces them, so a lock taken by the producer is released where it was taken.

    While nothing happens, the sign is sent every so many seconds. When the reader leaves, the work is stopped at once.
    """
    loop, ready = asyncio.get_running_loop(), asyncio.Queue()  # finished items wait here
    done, signal = object(), StopSignal()  # marks the end, and tells the work that the reader has left

    def hand_over(item: object) -> None:  # called on the producer's thread
        """Put an item where the reader waits for it."""
        try:  # the web server may be closing
            loop.call_soon_threadsafe(ready.put_nowait, item)  # the reader is on another thread
        except RuntimeError:  # it is closed
            signal.stop()  # nobody reads any more

    def work() -> None:  # runs on its own thread
        """Produce every item, or stop early when the reader has left."""
        try:  # the end must be marked in every case
            with listening_to(signal):  # a call of the model can be stopped
                for item in items:  # pull the work forward
                    hand_over(item)  # to the reader
                    if signal.stopped:  # nobody is reading any more
                        break  # do not go on for nothing
        except Stopped:  # the reader left while the model was asked
            pass  # as wanted, so no error in the terminal
        finally:  # finished, stopped or failed
            getattr(items, "close", lambda: None)()  # close the producer here, so its lock is freed on this thread
            hand_over(done)  # let the reader stop waiting

    threading.Thread(target=work, daemon=True).start()  # begin
    try:  # the reader may leave at any time
        while True:  # until the end
            try:  # the model may be silent for a while
                item = await asyncio.wait_for(ready.get(), every)  # the next one
            except asyncio.TimeoutError:  # nothing yet
                if sign is not None:  # the reader wants to know
                    yield sign  # still at work
                continue  # wait again
            if item is done:  # everything was handed over
                return  # the end
            yield item  # as it was made
    finally:  # read to the end, or left
        signal.stop()  # cuts the connection to the model when one is open
