"""Slow test: the real cross-encoder ranks a relevant text higher."""
import pytest  # marker support

from ramayana_rag.retrieval.reranker import CrossEncoderReranker  # class under test


@pytest.mark.slow  # needs the downloaded model
def test_reranker_prefers_relevant_text():  # real model check
    """The text that answers the query scores higher than an unrelated one."""
    reranker = CrossEncoderReranker("cross-encoder/ms-marco-MiniLM-L-6-v2")  # small public model
    scores = reranker.score("Who is the king of Ayodhya?",  # the query
                            ["Dasaratha ruled Ayodhya as its king.", "The ocean was wide and blue."])  # candidates
    assert scores[0] > scores[1]  # relevant text wins
