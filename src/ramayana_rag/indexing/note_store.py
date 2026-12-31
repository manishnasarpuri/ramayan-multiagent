"""JSON file store for the short fact notes of each chapter.

Search: gives the facts of the chapters. Filled by the notes command.
"""
import json  # reads and writes the store file
import os  # replaces the file in one step
import re  # takes a note apart
from dataclasses import dataclass  # record of one note
from pathlib import Path  # type of the file location

_NOTE = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])?\s*(.+?)\s*\[([\d,\s\u2013-]+)\]\.?\s*$")  # a fact and the paragraphs it comes from
_NUMBERS = re.compile(r"(\d+)(?:\s*[-\u2013]\s*(\d+))?")  # single numbers and ranges


@dataclass(frozen=True)  # immutable record
class Note:  # one fact
    """One fact of a chapter and the paragraphs it comes from."""

    text: str  # one sentence
    paragraphs: tuple[int, ...]  # counted from 1, as in the citations


def usable(text: str) -> bool:  # what the model wrote about a chapter
    """Return True when a text holds at least one fact with its source."""
    return any(map(_NOTE.match, text.splitlines()))  # one is enough


class NoteStore:  # one job: notes by chapter
    """Keeps the notes as the model wrote them and hands them out one by one; notices when another program adds some."""

    def __init__(self, path: Path) -> None:  # the file location is injected
        self._path = Path(path)  # remember where the file lives
        self._data: dict[str, str] = {}  # chapter to its notes
        self._usable: set[str] = set()  # chapters with at least one fact
        self._read = 0.0  # age of the file when it was last read

    def _load(self) -> dict[str, str]:  # the notes as they are now
        """Return all notes, reading the file again when it has changed."""
        changed = self._path.stat().st_mtime if self._path.exists() else 0.0  # when it was written
        if changed != self._read:  # new or changed
            self._data, self._read = json.loads(self._path.read_text(encoding="utf-8")) if changed else {}, changed  # read it
            self._usable = {place for place, text in self._data.items() if usable(text)}  # found once, because it is asked for often
        return self._data  # chapter to notes

    def put(self, place: str, text: str) -> None:  # write side
        """Save the notes of a chapter; a reader never sees a half-written file."""
        data = {**self._load(), place: text}  # with the new chapter
        self._path.parent.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
        draft = self._path.with_suffix(".part")  # written beside the real file
        draft.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")  # complete first
        os.replace(draft, self._path)  # then take its place in one step

    def places(self) -> set[str]:  # what is there
        """Return the chapters that have notes with at least one usable fact."""
        self._load()  # as they are now
        return set(self._usable)  # a copy

    def get(self, place: str) -> list[Note]:  # read side
        """Return the notes of a chapter in order; lines without a source are left out."""
        notes = []  # facts with a source
        for match in filter(None, map(_NOTE.match, self._load().get(place, "").splitlines())):  # every usable line
            numbers = [n for first, last in _NUMBERS.findall(match[2]) for n in range(int(first), int(last or first) + 1)]  # paragraphs named
            notes.append(Note(match[1], tuple(dict.fromkeys(numbers))))  # each paragraph once
        return notes  # empty for an unknown chapter
