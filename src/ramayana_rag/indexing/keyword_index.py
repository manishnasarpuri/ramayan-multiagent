"""BM25 keyword index over chunk text, saved as a pickle file, or as plain text for a host.

Search: finds sections by their words. Filled when the index is built.
"""
import json  # the same as plain text, which cannot run anything when it is read
import pickle  # persists the chunks and tokens
import re  # splits text into word tokens
import unicodedata  # strips diacritics so Sita and Sita with accents match
from dataclasses import asdict  # a section as plain fields
from pathlib import Path  # type of the file location

from rank_bm25 import BM25Okapi  # the ranking function

from ramayana_rag.domain.models import Chunk, Hit  # records stored and returned


def tokenize(text: str) -> list[str]:  # shared by indexing and querying so both agree
    """Return lower-case ASCII word tokens with diacritics removed."""
    plain = unicodedata.normalize("NFKD", text)  # split accented letters into base letter plus mark
    plain = "".join(c for c in plain if not unicodedata.combining(c))  # drop the marks
    return re.findall(r"[a-z0-9]+", plain.lower())  # keep only word characters


class BM25KeywordIndex:  # implements the KeywordIndex protocol
    """Ranks chunks against a query with BM25."""

    def __init__(self, path: Path) -> None:  # the file location is injected
        self._path = Path(path)  # remember where the file lives
        self._chunks: list[Chunk] = []  # every indexed chunk, in order
        self._tokens: list[list[str]] = []  # token list of each chunk, same order
        self._bm25: BM25Okapi | None = None  # ranking model, built when data exists
        if self._path.exists():  # an earlier run may have saved an index
            if self._path.suffix == ".json":  # on a host
                saved = json.loads(self._path.read_text(encoding="utf-8"))  # text only
                self._chunks, self._tokens = [Chunk(**chunk) for chunk in saved["chunks"]], saved["tokens"]  # restore the data
            else:  # made on this computer
                with self._path.open("rb") as handle:  # open the pickle for reading
                    self._chunks, self._tokens = pickle.load(handle)  # restore the data
            self._rebuild()  # recreate the ranking model from the tokens

    def add(self, chunks: list[Chunk]) -> None:  # write side of the protocol
        """Index the chunks and persist the file."""
        self._chunks.extend(chunks)  # keep the chunk records for building hits
        self._tokens.extend(tokenize(c.search_text) for c in chunks)  # tokenize each new chunk
        self._rebuild()  # BM25 statistics depend on the whole corpus
        self._path.parent.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
        with self._path.open("wb") as handle:  # open the pickle for writing
            pickle.dump((self._chunks, self._tokens), handle)  # save data, not the model

    def save_as_text(self, path: Path) -> None:  # for a host
        """Write the same data as plain text; the file must end with .json."""
        path.write_text(json.dumps({"chunks": [asdict(chunk) for chunk in self._chunks], "tokens": self._tokens}), encoding="utf-8")  # no program objects

    def titles(self) -> dict[str, str]:  # chapter names and titles, read from the indexed sections
        """Return the title of every indexed chapter by its name, such as 'Ayodhya 12'."""
        return {f"{chunk.kanda} {chunk.sarga}": chunk.title for chunk in self._chunks}  # one entry per chapter

    def words(self) -> set[str]:  # for the coverage agent
        """Return every word of the book, in plain small letters."""
        return {word for tokens in self._tokens for word in tokens}  # each once

    def search(self, query: str, k: int, kanda: str | None) -> list[Hit]:  # read side of the protocol
        """Return up to k chunks that share a word with the query, best first."""
        if self._bm25 is None:  # nothing indexed yet
            return []  # no results possible
        words = set(tokenize(query))  # distinct query words
        scores = self._bm25.get_scores(list(words))  # one score per chunk
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)  # best score first
        hits: list[Hit] = []  # results collected so far
        for i in order:  # walk from best to worst
            chunk = self._chunks[i]  # the candidate chunk
            if kanda is not None and chunk.kanda != kanda:  # outside the requested book
                continue  # skip it
            if not words.intersection(self._tokens[i]):  # shares no word with the query
                continue  # a zero-overlap chunk is not a keyword match
            hits.append(Hit(chunk.chunk_id, chunk.kanda, chunk.sarga, chunk.para_start, chunk.para_end, chunk.text, float(scores[i]), chunk.title))  # convert to a Hit
            if len(hits) == k:  # enough results
                break  # stop early
        return hits  # best first

    def _rebuild(self) -> None:  # refreshes the ranking model
        """Create the BM25 model from the current tokens."""
        self._bm25 = BM25Okapi(self._tokens) if self._tokens else None  # an empty corpus cannot be ranked
