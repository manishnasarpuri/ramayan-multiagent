"""A tiny invented book with models that compare words, shared by the tests of the search and the agents."""
import re  # splits texts into words

import numpy as np  # vectors of the sections

from ramayana_rag.domain.models import Hit  # a section
from ramayana_rag.indexing.note_store import NoteStore  # facts
from ramayana_rag.retrieval.hierarchical import HierarchicalSearch  # unit under test

BOOK = {  # chapter to title, paragraphs and facts
    "Bala 1": ("The boat", ["A ferryman builds a boat.", "He paints it blue."], "- The ferryman builds a boat [1].\n- The boat is blue [2]."),  # first book
    "Bala 2": ("The storm", ["Clouds gather over the river.", "Varuna sends a storm.", "The boat sinks."], "- Varuna sends a storm that sinks the boat [2, 3]."),  # its second chapter
    "Yuddha 1": ("The feast", ["The village cooks rice.", "Everybody sings for Mitra."], "- The village holds a feast for Mitra [1, 2]."),  # another book
}
WORDS = sorted({word for title, paragraphs, notes in BOOK.values() for word in re.findall(r"[a-z]+", " ".join([title, *paragraphs, notes]).lower())})  # one direction for each word


class WordEmbedder:  # implements the Embedder protocol
    """Two texts are close when they share words."""

    def embed(self, texts):  # one vector per text
        """Return the counted words of every text, with length one."""
        table = np.array([[text.lower().count(word) for word in WORDS] for text in texts], dtype=float) + 1e-6  # never all zero
        return (table / np.linalg.norm(table, axis=1, keepdims=True)).tolist()  # unit vectors

    def embed_query(self, query):  # the question side
        """Return the vector of a question."""
        return self.embed([query])[0]  # the same way


class WordReranker:  # implements the Reranker protocol
    """Counts shared words and records what it was asked to read."""

    def __init__(self):  # nothing read yet
        """Start with an empty record."""
        self.read = []  # texts of every call

    def score(self, query, texts):  # one number per text
        """Return the share of the words of the query that a text holds."""
        self.read.append(list(texts))  # remember them
        wanted = set(re.findall(r"[a-z]+", query.lower()))  # words of the question
        return [len(wanted & set(re.findall(r"[a-z]+", text.lower()))) / max(len(wanted), 1) for text in texts]  # between 0 and 1


class Parents(dict):  # full chapters
    """Chapters by name."""


class NoWords:  # implements the search side of the KeywordIndex protocol
    """Finds nothing by words."""

    def search(self, query, k, kanda):  # same shape as the real method
        """Return no hits."""
        return []  # the other levels must do


def search(folder, words=1000, chapter_words=100):  # builds the unit under test
    """Return a hierarchical search over the small book, and its reranker."""
    notes = NoteStore(folder / "notes.json")  # empty
    for place, (_, _, facts) in BOOK.items():  # every chapter
        notes.put(place, facts)  # its facts
    sections = [Hit(f"{place}:{n}-{n}", place.split()[0], int(place.split()[1]), n, n, text, 0.0, title) for place, (title, paragraphs, _) in BOOK.items() for n, text in enumerate(paragraphs, 1)]  # one per paragraph
    embedder, reranker = WordEmbedder(), WordReranker()  # both count words
    parents = Parents({place: "\n\n".join(paragraphs) for place, (_, paragraphs, _) in BOOK.items()})  # full text
    return HierarchicalSearch(embedder, reranker, NoWords(), (sections, np.array(embedder.embed([hit.text for hit in sections]), "float32")), parents, {place: title for place, (title, _, _) in BOOK.items()}, notes, folder / "index", words, chapter_words), reranker  # wired
