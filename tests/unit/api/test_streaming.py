"""Tests for the Server-Sent Events formatter."""
import asyncio  # runs a reply
import json  # decodes the data line of a frame
import threading  # names the threads
import time  # a slow model
from contextlib import aclosing  # leaves a reply

from ramayana_rag.api.streaming import format_event, on_one_thread  # functions under test
from ramayana_rag.llm.stopping import stoppable  # notices that the reader has left


def test_format_event_frame():  # one frame has an event line, a data line and a blank line
    """A frame carries the event name and the JSON data, ended by a blank line."""
    frame = format_event("status", {"text": "Searching"})  # build one frame
    lines = frame.split("\n")  # split it into its lines
    assert lines[0] == "event: status"  # first line names the event
    assert json.loads(lines[1][len("data: "):]) == {"text": "Searching"}  # second line holds the JSON
    assert frame.endswith("\n\n")  # a blank line closes the frame


def read(frames, most=None):  # as the web server does
    """Return the items of a reply, or only the first ones, as a reader who leaves then."""
    async def collect():  # the reply is read in the web server's own loop
        """Take one item after the other."""
        got = []  # what arrived
        async with aclosing(frames()) as reply:  # leaving closes it
            async for item in reply:  # as soon as it is there
                got.append(item)  # keep it
                if len(got) == most:  # the reader has had enough
                    break  # leave
        return got  # everything until then
    return asyncio.run(collect())  # one reply


def test_work_stays_on_one_thread():  # a lock must be released where it was taken
    """The producer runs on a single thread."""
    lock, used = threading.RLock(), []  # same kind of lock as the models use
    def produce():  # holds the lock over several items
        with lock:  # taken on the first item
            for number in range(4):  # a few items
                used.append(threading.get_ident())  # where this ran
                yield number  # hand it over
    assert read(lambda: on_one_thread(produce())) == [0, 1, 2, 3] and len(set(used)) == 1  # all items, one producer thread
    assert lock.acquire(timeout=2)  # free again


def test_a_sign_of_life_while_nothing_happens():  # so that the page can notice a click on Stop
    """The model may need half a minute before its first word."""
    def slow():  # a model that reads for a while
        time.sleep(0.25)  # nothing to show
        yield "word"  # at last
    got = read(lambda: on_one_thread(slow(), "still here", 0.1))  # a sign every tenth of a second
    assert got[0] == "still here" and got[-1] == "word"  # first signs, then the word


def test_leaving_stops_the_work():  # the reader has clicked Stop
    """The signal reaches the thread that does the work."""
    ended = threading.Event()  # the work is over
    def endless():  # a model that never finishes
        with stoppable():  # as every call of a model
            pass  # nothing asked yet
        yield "first"  # the reader leaves after this
        try:  # wait like a silent model
            while True:  # for ever
                time.sleep(0.02)  # still reading
                with stoppable():  # raises once the reader has left
                    pass  # not yet
        finally:  # stopped
            ended.set()  # say so
    assert read(lambda: on_one_thread(endless()), 1) == ["first"] and ended.wait(2)  # it ends by itself
