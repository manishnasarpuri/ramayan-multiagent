"""Tests for the shared model lock."""
import threading  # supplies the lock type to compare against

from ramayana_rag.llm.model_lock import MODEL_LOCK  # the lock under test


def test_lock_is_a_single_shared_lock():  # one module-level lock
    """The lock is a real lock and importing it twice gives the same object."""
    from ramayana_rag.llm import model_lock  # second import path to the same module
    assert model_lock.MODEL_LOCK is MODEL_LOCK  # both names point at one object
    assert isinstance(MODEL_LOCK, type(threading.RLock()))  # it is a reentrant lock, so a route can hold it while the client takes it again
