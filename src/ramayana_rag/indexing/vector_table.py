"""Keeps the vectors of a list of texts in one file, so that they are computed only once.

Used by the search on every level of the book.
"""
import json  # names the texts the saved vectors belong to
import zlib  # error of a damaged file
from hashlib import sha256  # a short name for all texts together
from pathlib import Path  # location of the file
from zipfile import BadZipFile  # another one

import numpy as np  # thousands of vectors at once

from ramayana_rag.domain.protocols import Embedder  # turns texts into vectors

BATCH = 64  # texts turned into vectors at a time


def _saved(cache: Path, name: str) -> np.ndarray | None:  # reads the file of an earlier start
    """Return the saved vectors of these texts, or None when there are none or the file is damaged."""
    try:  # the file may be missing, or cut off when the disk was full
        with np.load(cache) as saved:  # name and vectors
            return saved["vectors"] if str(saved["name"]) == name else None  # other texts need other vectors
    except (OSError, ValueError, KeyError, EOFError, BadZipFile, zlib.error):  # everything a damaged file may cause
        return None  # they are computed again


def load_vectors(texts: list[str], embedder: Embedder, cache: Path) -> np.ndarray:  # one row for each text
    """Return the saved vectors when they belong to these texts, otherwise compute and save them."""
    if not texts:  # an empty book
        return np.zeros((0, 0), dtype="float32")  # an empty table
    name = sha256(json.dumps(texts).encode()).hexdigest()  # changes with every text
    saved = _saved(Path(cache), name)  # from an earlier start
    if saved is not None:  # they belong to these texts
        return saved  # nothing to compute
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # texts of one length are quicker together
    vectors: list = [None] * len(texts)  # one for each text
    for start in range(0, len(order), BATCH):  # keeps the memory small
        part = order[start:start + BATCH]  # the next ones
        for i, vector in zip(part, embedder.embed([texts[i] for i in part])):  # in the order of the part
            vectors[i] = vector  # back in its place
    table = np.array(vectors, dtype="float32")  # one block
    Path(cache).parent.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
    draft = Path(cache).with_suffix(".part")  # half a table never gets the final name
    with draft.open("wb") as file:  # a name without the usual ending is kept as it is
        np.savez(file, name=name, vectors=table)  # for the next start
    draft.replace(cache)  # complete, so it may be used
    return table  # freshly computed
