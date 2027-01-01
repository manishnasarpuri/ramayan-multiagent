"""JSON file store for the full text of each sarga.

Search: gives the full text of a chapter; also opens a source below an answer. Filled when the index is built.
"""
import json  # reads and writes the store file
from pathlib import Path  # type of the file location

from ramayana_rag.indexing.misprints import corrected  # a name the scan got wrong


class JsonParentStore:  # implements the ParentStore protocol
    """Keeps sarga text by sarga id in one JSON file."""

    def __init__(self, path: Path) -> None:  # the file location is injected
        self._path = Path(path)  # remember where the file lives
        self._data: dict[str, str] = {}  # in-memory copy of the stored texts
        if self._path.exists():  # an earlier run may have saved data
            self._data = {place: corrected(text) for place, text in json.loads(self._path.read_text(encoding="utf-8")).items()}  # load it back

    def put(self, sarga_id: str, text: str) -> None:  # write side of the protocol
        """Save the sarga text under its id and persist the file."""
        self._data[sarga_id] = text  # update the in-memory copy
        self._path.parent.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
        self._path.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")  # persist, keeping diacritics readable

    def ids(self) -> set[str]:  # what is there
        """Return the ids of all stored sargas."""
        return set(self._data)  # a copy

    def get(self, sarga_id: str) -> str | None:  # read side of the protocol
        """Return the sarga text, or None if the id is unknown."""
        return self._data.get(sarga_id)  # dict lookup gives None when missing
