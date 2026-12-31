"""Writes short fact notes for every chapter that has none.

Used by the notes command only.
"""
from typing import Callable, Iterator  # types of the injected functions

from ramayana_rag.domain.protocols import ChatModel, ParentStore  # interfaces this class depends on
from ramayana_rag.indexing.note_store import NoteStore, usable  # where the notes go
from ramayana_rag.llm.errors import ModelFailedError  # the server gave up on a reply
from ramayana_rag.reasoning.prompts import notes_messages  # prompt text lives in prompts.py


class NoteWriter:  # one job: notes for chapters
    """Goes through the chapters one by one, can be stopped and started again, and gives way to questions."""

    def __init__(self, chat: ChatModel, steadier: ChatModel, parents: ParentStore, titles: dict[str, str], store: NoteStore, give_way: Callable[[], None]) -> None:  # all injected
        """Store the models, the text and the places to write to."""
        self._chat = chat  # writes the notes
        self._steadier = steadier  # the same model, set to avoid repeating itself
        self._parents = parents  # full chapter text
        self._titles = titles  # every chapter with its title, in story order
        self._store = store  # finished notes
        self.unfinished: list[str] = []  # chapters without usable notes after a run
        self._give_way = give_way  # waits while a question is being answered

    def run(self) -> Iterator[tuple[str, int, int]]:  # one step per chapter
        """Write the missing notes and yield each chapter with the number done and the number of all chapters; unfinished names those that did not work."""
        self.unfinished = []  # of this run
        for place in [place for place in self._titles if place not in self._store.places()]:  # what is left
            self._give_way()  # questions go first
            text = self._write(place)  # up to two tries
            if not usable(text):  # it would count as done although nobody can use it
                self.unfinished.append(place)  # the next run tries it again
                continue  # go on with the others
            self._store.put(place, text)  # saved at once
            yield place, len(self._store.places()), len(self._titles)  # progress

    def _write(self, place: str) -> str:  # one chapter
        """Return the notes of a chapter; when the model repeats itself without end or gives no usable fact, it is asked again more steadily."""
        messages = notes_messages(place, self._titles[place], (self._parents.get(place) or "").split("\n\n"))  # numbered paragraphs
        try:  # the server cuts off endless repetition with an error
            text = self._chat.chat("generator", messages, False).strip()  # the usual way
        except ModelFailedError:  # cut off
            text = ""  # nothing to use
        return text if usable(text) else self._steadier.chat("generator", messages, False).strip()  # once more, a little differently
