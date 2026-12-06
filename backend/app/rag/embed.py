"""Local multilingual embeddings (handles Malayalam) via fastembed/ONNX.

The model is loaded lazily and cached so the worker only loads it once.
e5 models expect 'passage:' / 'query:' prefixes.
"""
import os
from functools import lru_cache
from ..config import settings

_CACHE_DIR = os.environ.get("FASTEMBED_CACHE_PATH", "/models")


@lru_cache(maxsize=1)
def _get_model():
    from fastembed import TextEmbedding
    return TextEmbedding(model_name=settings.embed_model, cache_dir=_CACHE_DIR)


def embed_passages(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = _get_model()
    prefixed = [f"passage: {t}" for t in texts]
    return [list(map(float, v)) for v in model.embed(prefixed)]


def embed_query(text: str) -> list[float]:
    model = _get_model()
    vecs = list(model.embed([f"query: {text}"]))
    return list(map(float, vecs[0]))
