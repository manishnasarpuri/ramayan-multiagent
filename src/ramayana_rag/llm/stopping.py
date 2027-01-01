"""Lets the reader stop a question at once, also while the model is still reading and has sent nothing.

The engine makes one signal for each question. A call of the model hands its connection to the signal, and a stop cuts it from another thread.
"""
import socket  # cuts a connection
import threading  # one signal for the thread that works on a question
from contextlib import contextmanager  # a call that can be stopped
from typing import Iterator  # return type

import httpx  # errors of a connection that was cut

from ramayana_rag.llm.errors import Stopped  # tells a stop from a failure

_CONNECTED = ("connection.connect_tcp.complete", "connection.start_tls.complete")  # moments at which httpx has a new connection, plain or encrypted
_here = threading.local()  # the signal of the question this thread works on


class StopSignal:  # one for each question
    """Remembers that the reader has left, and cuts the connection to the model that is open at that moment."""

    def __init__(self) -> None:  # nobody has left yet
        """Begin without a connection."""
        self.stopped = False  # no new call of the model may begin
        self.expired = False  # stopped because the question took too long, while the reader is still there
        self._connection: socket.socket | None = None  # of the call that is running
        self._lock = threading.Lock()  # the reader and the work are on different threads

    def stop(self) -> None:  # called when the reader leaves
        """Stop the work: cut the open connection, and let no new call begin."""
        with self._lock:  # no connection may slip through
            self.stopped = True  # from now on
            self._cut()  # wakes the thread that waits for the model

    def expire(self) -> None:  # called by a clock
        """Stop the work because it took too long; the reader is told."""
        if not self.stopped:  # otherwise the reader has left before
            self.expired = True  # the reason
            self.stop()  # the same way

    @property  # read like a value
    def left(self) -> bool:  # asked while a reply is sent
        """Return True when nobody is reading any more."""
        return self.stopped and not self.expired  # the reader stopped it

    def keep(self, connection: socket.socket | None) -> None:  # called by a running call
        """Remember the open connection, or forget it at the end of the call."""
        with self._lock:  # as above
            self._connection = connection  # the only one, because a question asks one thing at a time
            if self.stopped:  # the reader left while it was being made
                self._cut()  # it is not needed

    def _cut(self) -> None:  # with the lock held
        """Hang up; the thread that reads from the connection gets an error at once."""
        if self._connection is not None:  # a call is running
            try:  # the other side may have hung up already
                socket.socket.shutdown(self._connection, socket.SHUT_RDWR)  # the plain way, also for an encrypted connection
            except OSError:  # it is closed
                pass  # just as good


@contextmanager  # used with "with"
def listening_to(signal: StopSignal) -> Iterator[None]:  # around the work on one question
    """Let every call of a model on this thread be stopped by the signal."""
    _here.signal = signal  # found by stoppable
    try:  # the work may fail
        yield  # the whole question
    finally:  # in every case
        _here.signal = None  # the thread may get other work


def present() -> StopSignal | None:  # for the engine
    """Return the signal of the question this thread works on."""
    return getattr(_here, "signal", None)  # none in tests


@contextmanager  # used with "with"
def stoppable() -> Iterator[dict]:  # around one call of a model
    """Give the extra settings of a request that can be stopped, and raise Stopped when the reader has left."""
    signal = getattr(_here, "signal", None)  # none for the notes command and in tests
    if signal is None:  # nobody can stop it
        yield {}  # an ordinary request
        return  # done
    if signal.stopped:  # the reader left before
        raise Stopped  # nothing is asked, so nothing is paid

    def trace(event: str, info: dict) -> None:  # httpx reports every step of a request here
        """Hand a new connection to the signal."""
        if event in _CONNECTED:  # it is open
            signal.keep(info["return_value"].get_extra_info("socket"))  # may be cut from now on

    try:  # the connection may be cut at any moment
        yield {"trace": trace}  # settings of the request
    except httpx.TransportError as error:  # a failure, or a stop
        if signal.stopped:  # it was cut on purpose
            raise Stopped from error  # no failure of the model
        raise  # a real one
    finally:  # the call is over
        signal.keep(None)  # nothing to cut any more
