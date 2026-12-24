"""Cross-encoder reranker.

Stage 6 of 9: puts the sections and titles found in order.
"""
from sentence_transformers import CrossEncoder  # local cross-encoder model loader

from ramayana_rag.indexing.precision import CHIP, model_options  # half precision on a GPU, and its lock

BATCH = 8  # pairs read together; larger batches were slower on the test Mac
MAX_TOKENS = 512  # longest question and section pair read; longer ones are slow and add little


class CrossEncoderReranker:  # implements the Reranker protocol
    """Scores query and text pairs with a local cross-encoder."""

    def __init__(self, model_name: str) -> None:  # the model name is injected
        self._model = CrossEncoder(model_name, max_length=MAX_TOKENS, model_kwargs=model_options())  # downloads on first use, then loads from cache

    def score(self, query: str, texts: list[str]) -> list[float]:  # the only method of the protocol
        """Return one relevance score per text; higher is more relevant."""
        if not texts:  # nothing to score
            return []  # avoid calling the model with an empty batch
        with CHIP:  # other searches wait here
            raw = self._model.predict([(query, t) for t in texts], batch_size=BATCH)  # score every query and text pair
        return [float(x) for x in raw]  # plain floats, no numpy types leak out
