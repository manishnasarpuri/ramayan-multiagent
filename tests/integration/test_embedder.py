"""Slow test for SentenceTransformerEmbedder; loads the real model."""
import pytest  # marks and skips

from ramayana_rag.config.settings import Settings  # supplies the chosen model name
from ramayana_rag.indexing.embedder import SentenceTransformerEmbedder  # class under test


@pytest.mark.slow  # needs the downloaded model
def test_embedder_output_length():  # one vector per text, all the same length
    embedder = SentenceTransformerEmbedder(Settings().embed_model)  # load the chosen model
    vectors = embedder.embed(["Rama went to the forest.", "Sita was in Lanka."])  # two short texts
    assert len(vectors) == 2  # one vector per text
    assert len(vectors[0]) == len(vectors[1]) > 0  # equal, non-empty dimensions
