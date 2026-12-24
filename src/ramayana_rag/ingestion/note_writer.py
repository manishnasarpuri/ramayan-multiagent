"""Writes short fact notes for every chapter that has none.

Not a stage of answering: run by the notes command, before quick answers can be used.
"""
from typing import Callable, Iterator  # types of the injected functions

import httpx  # its error for a reply that was cut off

from ramayana_rag.domain.protocols import ChatModel, ParentStore  # interfaces this class depends on
from ramayana_rag.indexing.note_store import NoteStore  # where the notes go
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
        self._give_way = give_way  # waits while a question is being answered

    def run(self) -> Iterator[tuple[str, int, int]]:  # one step per chapter
        """Write the missing notes and yield each chapter with the number done and the number of all chapters."""
        for place in [place for place in self._titles if place not in self._store.places()]:  # what is left
            self._give_way()  # questions go first
            self._store.put(place, self._write(place))  # saved at once
            yield place, len(self._store.places()), len(self._titles)  # progress

    def _write(self, place: str) -> str:  # one chapter
        """Return the notes of a chapter; a chapter on which the model repeats itself without end is asked again more steadily."""
        messages = notes_messages(place, self._titles[place], (self._parents.get(place) or "").split("\n\n"))  # numbered paragraphs
        try:  # the server cuts off endless repetition with an error
            return self._chat.chat("generator", messages, False).strip()  # the usual way
        except httpx.HTTPStatusError:  # cut off
            return self._steadier.chat("generator", messages, False).strip()  # once more, a little differently
