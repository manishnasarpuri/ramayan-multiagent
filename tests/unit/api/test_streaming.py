"""Tests for the Server-Sent Events formatter."""
import json  # decodes the data line of a frame

from ramayana_rag.api.streaming import format_event  # function under test


def test_format_event_frame():  # one frame has an event line, a data line and a blank line
    """A frame carries the event name and the JSON data, ended by a blank line."""
    frame = format_event("status", {"text": "Searching"})  # build one frame
    lines = frame.split("\n")  # split it into its lines
    assert lines[0] == "event: status"  # first line names the event
    assert json.loads(lines[1][len("data: "):]) == {"text": "Searching"}  # second line holds the JSON
    assert frame.endswith("\n\n")  # a blank line closes the frame


def test_work_stays_on_one_thread():  # a lock must be released where it was taken
    """The producer runs on a single thread even when the reader changes threads."""
    import threading  # names the threads
    from concurrent.futures import ThreadPoolExecutor  # readers on several threads
    from ramayana_rag.api.streaming import on_one_thread  # function under test
    lock, used = threading.RLock(), []  # same kind of lock as the models use
    def produce():  # holds the lock over several items
        with lock:  # taken on the first item
            for number in range(4):  # a few items
                used.append(threading.get_ident())  # where this ran
                yield number  # hand it over
    items = on_one_thread(produce())  # wrapped
    got = [ThreadPoolExecutor(1).submit(next, items).result(timeout=5) for _ in range(4)]  # a new reader thread each time
    assert got == [0, 1, 2, 3] and list(items) == [] and len(set(used)) == 1  # all items, one producer thread
    assert lock.acquire(timeout=2)  # free again
