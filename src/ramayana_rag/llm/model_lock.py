"""The single lock that keeps model calls from running at the same time.

Stages 2 to 8 of 9: held while a question is answered, so that the next one waits.
"""
import threading  # supplies the lock

MODEL_LOCK = threading.RLock()  # reentrant, so the web route can hold it for a whole question while the model client takes it again on the same thread (a plain Lock deadlocks there)
