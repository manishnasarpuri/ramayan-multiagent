"""One reading by the storyteller, made in the background, so that the page never has to wait for it.

Stage 9 of 9: the page starts it, looks in now and then for finished parts, and may stop it.
"""
import threading  # works beside the page
from contextlib import closing  # ends the helper in every case

from ramayana_rag.voice.storyteller import Storyteller  # speaks


class Reading:  # one answer being read
    """Collects the recordings of all parts in order."""

    def __init__(self, storyteller: Storyteller, parts: list[tuple[str, str]]) -> None:  # begins at once
        """Start speaking in the background."""
        self.total = len(parts)  # how many recordings there will be
        self.sounds: list[bytes] = []  # finished ones
        self.over = False  # nothing more will come
        self._enough = threading.Event()  # set when the reader wants silence
        threading.Thread(target=self._work, args=(storyteller, parts), daemon=True).start()  # ends with the app

    def stop(self) -> None:  # a button, or a new question
        """Stop speaking; the memory of the voice is free a moment later."""
        self._enough.set()  # noticed at the next sign of life

    def _work(self, storyteller: Storyteller, parts: list[tuple[str, str]]) -> None:  # in its own thread
        """Collect part after part until all are made or the reader has had enough."""
        try:  # it must be over in the end, whatever happens
            with closing(storyteller.tell(parts)) as recordings:  # closing it stops the helper
                for sound in recordings:  # several times a second
                    if self._enough.is_set():  # stopped
                        return  # the helper goes too
                    if sound:  # not only a sign of life
                        self.sounds.append(sound)  # ready to be played
        finally:  # finished, stopped or failed
            self.over = True  # the page can stop looking
