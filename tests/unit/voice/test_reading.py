"""A reading in the background: it collects the parts and can be stopped."""
import time  # waits for the background

from ramayana_rag.voice.reading import Reading  # unit under test


class Teller:  # stands in for the storyteller
    """Speaks slowly and remembers whether it was closed."""

    closed = False  # not yet

    def tell(self, parts):  # like the real one
        """Yield a sign of life and a recording for every part."""
        try:  # closing ends up below
            for text, _ in parts:  # in order
                time.sleep(.05)  # it takes a while
                yield b""  # still working
                yield text.encode()  # the recording
        finally:  # finished or closed
            self.closed = True  # the helper would be gone


def wait_for(reading):  # at most two seconds
    """Wait until the reading is over."""
    for _ in range(100):  # not for ever
        if reading.over:  # finished
            return  # go on
        time.sleep(.02)  # a moment


def test_all_parts_are_collected_in_order():  # the usual way
    teller = Teller()  # slow
    reading = Reading(teller, [("One", "x"), ("Two", "y")])  # begins at once
    assert not reading.over and reading.total == 2  # the page need not wait
    wait_for(reading)  # let it finish
    assert reading.sounds == [b"One", b"Two"] and reading.over and teller.closed  # everything is there


def test_a_reading_can_be_stopped():  # its memory must be free again
    teller = Teller()  # slow
    reading = Reading(teller, [(str(n), "x") for n in range(50)])  # a long one
    reading.stop()  # enough
    wait_for(reading)  # it notices soon
    assert reading.over and teller.closed and len(reading.sounds) < 5  # most was never made
