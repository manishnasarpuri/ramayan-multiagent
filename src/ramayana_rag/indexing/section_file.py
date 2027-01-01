"""The sections of the book and their vectors in one plain file, for a host.

A host only reads the finished index. With this file it needs no vector database, so the known weaknesses of that package are not there either.
"""
import json  # the sections as text
from dataclasses import asdict  # a section as plain fields
from pathlib import Path  # location of the file

import numpy as np  # all vectors in one table

from ramayana_rag.domain.models import Hit  # one section

SECTION_FILE = "sections.npz"  # inside the index folder


def save(path: Path, sections: list[Hit], vectors: np.ndarray) -> None:  # on the owner's computer
    """Write the sections and their vectors, in the same order."""
    np.savez_compressed(path, sections=np.array(json.dumps([asdict(section) for section in sections])), vectors=vectors.astype("float32"))  # text and numbers only, no program objects


def load(path: Path) -> tuple[list[Hit], np.ndarray]:  # on the host
    """Return the sections and their vectors; a file with program objects in it is refused."""
    with np.load(path, allow_pickle=False) as saved:  # such objects could run something
        return [Hit(**{**section, "cites": tuple(section["cites"])}) for section in json.loads(str(saved["sections"]))], saved["vectors"]  # as the database gives them
