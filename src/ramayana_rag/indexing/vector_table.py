"""Keeps the vectors of a list of texts in one file, so that they are computed only once.

Used by the search on every level of the book.
"""
import json  # names the texts the saved vectors belong to
from hashlib import sha256  # a short name for all texts together
from pathlib import Path  # location of the file

import numpy as np  # thousands of vectors at once

from ramayana_rag.domain.protocols import Embedder  # turns texts into vectors

BATCH = 64  # texts turned into vectors at a time


def load_vectors(texts: list[str], embedder: Embedder, cache: Path) -> np.ndarray:  # one row for each text
    """Return the saved vectors when they belong to these texts, otherwise compute and save them."""
    if not texts:  # an empty book
        return np.zeros((0, 0), dtype="float32")  # an empty table
    name = sha256(json.dumps(texts).encode()).hexdigest()  # changes with every text
    if Path(cache).exists():  # an earlier run saved them
        with np.load(cache) as saved:  # name and vectors
            if str(saved["name"]) == name:  # still the same texts
                return saved["vectors"]  # nothing to compute
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))  # texts of one length are quicker together
    vectors: list = [None] * len(texts)  # one for each text
    for start in range(0, len(order), BATCH):  # keeps the memory small
        part = order[start:start + BATCH]  # the next ones
        for i, vector in zip(part, embedder.embed([texts[i] for i in part])):  # in the order of the part
            vectors[i] = vector  # back in its place
    table = np.array(vectors, dtype="float32")  # one block
    Path(cache).parent.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
    with Path(cache).open("wb") as file:  # a name without the usual ending is kept as it is
        np.savez(file, name=name, vectors=table)  # for the next start
    return table  # freshly computed
