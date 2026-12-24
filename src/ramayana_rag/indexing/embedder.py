"""Sentence-transformers embedder.

Stage 6 of 9: turns the question into numbers for the search by meaning. Also used when the index is built.
"""
from sentence_transformers import SentenceTransformer  # local embedding model loader

from ramayana_rag.indexing.precision import CHIP, model_options  # half precision on a GPU, and its lock


class SentenceTransformerEmbedder:  # implements the Embedder protocol
    """Turns texts into normalised vectors with a local model."""

    def __init__(self, model_name: str, query_prefix: str = "") -> None:  # the model name and its query instruction are injected
        self._model = SentenceTransformer(model_name, model_kwargs=model_options())  # downloads on first use, then loads from cache
        self._query_prefix = query_prefix  # text some models expect before a question, never before a passage

    def embed_query(self, query: str) -> list[float]:  # questions are encoded differently from passages
        """Return the unit-length vector of a question."""
        return self.embed([self._query_prefix + query])[0]  # one text, one vector

    def embed(self, texts: list[str]) -> list[list[float]]:  # passages
        """Return one unit-length vector for each text."""
        with CHIP:  # other searches wait here
            vectors = self._model.encode(texts, normalize_embeddings=True)  # unit vectors make cosine search exact
        return [[float(x) for x in row] for row in vectors]  # plain lists, no numpy types leak out
