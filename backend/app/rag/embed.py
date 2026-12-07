"""Embeddings for the knowledge base, from a choice of providers.

    local   fastembed/ONNX on this machine (default: multilingual-e5-large, handles Malayalam)
    gemini  Google embedding API        (default model: gemini-embedding-001)
    openai  OpenAI embedding API        (default model: text-embedding-3-small)
    custom  any OpenAI-compatible /v1/embeddings server (Ollama, LM Studio, Jina, vLLM...)

Claude is not offered: Anthropic has no embeddings API.

Every provider/model/size makes different vectors, so each indexed document
remembers the embedder's `key`; search only compares vectors with the same key.
Changing the embedder therefore means re-indexing (the KB page offers it).

Only the worker calls this module (indexing, chat replies, KB Test box), so the
local model is never loaded inside the api container.
"""
from __future__ import annotations

import os
from functools import lru_cache

from ..config import settings

_CACHE_DIR = os.environ.get("FASTEMBED_CACHE_PATH", "/models")
BATCH = 64  # texts per API request

PROVIDERS = ("local", "gemini", "openai", "custom")
DEFAULT_MODELS = {
    "local": settings.embed_model,  # intfloat/multilingual-e5-large
    "gemini": "gemini-embedding-001",
    "openai": "text-embedding-3-small",
    "custom": "",
}


def _uses_e5_prefixes(model: str) -> bool:
    # e5 models expect "query: " / "passage: " in front of the text
    return "e5" in model.lower()


class Embedder:
    provider = ""

    def __init__(self, model: str, dimensions: int | None = None, api_key: str = "", base_url: str = ""):
        self.model = model
        self.dimensions = dimensions or None
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    @property
    def key(self) -> str:
        """Identifies the vector space. Documents indexed under another key need re-indexing."""
        parts = [self.provider, self.model, str(self.dimensions or "default")]
        if self.provider == "custom":
            parts.append(self.base_url)
        return ":".join(parts)

    @property
    def label(self) -> str:
        size = f", {self.dimensions} dims" if self.dimensions else ""
        return f"{self.provider} / {self.model}{size}"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if _uses_e5_prefixes(self.model):
            texts = [f"passage: {t}" for t in texts]
        out: list[list[float]] = []
        for i in range(0, len(texts), BATCH):
            out.extend(self._embed(texts[i:i + BATCH], query=False))
        return out

    def embed_query(self, text: str) -> list[float]:
        if _uses_e5_prefixes(self.model):
            text = f"query: {text}"
        return self._embed([text], query=True)[0]

    def _embed(self, texts: list[str], query: bool) -> list[list[float]]:
        raise NotImplementedError


@lru_cache(maxsize=2)
def _fastembed_model(name: str):
    from fastembed import TextEmbedding
    return TextEmbedding(model_name=name, cache_dir=_CACHE_DIR)


class LocalEmbedder(Embedder):
    provider = "local"

    def __init__(self, model: str, **_):
        super().__init__(model)  # size is fixed by the model

    def _embed(self, texts, query):
        return [list(map(float, v)) for v in _fastembed_model(self.model).embed(texts)]


class GeminiEmbedder(Embedder):
    provider = "gemini"

    def _embed(self, texts, query):
        import google.generativeai as genai
        if not self.api_key:
            raise RuntimeError("No Gemini API key saved (Settings → API keys).")
        genai.configure(api_key=self.api_key)
        name = self.model if self.model.startswith(("models/", "tunedModels/")) else f"models/{self.model}"
        res = genai.embed_content(
            model=name,
            content=texts,
            task_type="retrieval_query" if query else "retrieval_document",
            output_dimensionality=self.dimensions,
        )
        return [list(map(float, v)) for v in res["embedding"]]


class OpenAIEmbedder(Embedder):
    provider = "openai"

    def _client(self):
        from openai import OpenAI
        if not self.api_key:
            raise RuntimeError("No OpenAI API key saved (Settings → API keys).")
        return OpenAI(api_key=self.api_key)

    def _embed(self, texts, query):
        kwargs = {"dimensions": self.dimensions} if self.dimensions else {}
        res = self._client().embeddings.create(model=self.model, input=texts, **kwargs)
        return [list(map(float, d.embedding)) for d in sorted(res.data, key=lambda d: d.index)]


class CustomEmbedder(OpenAIEmbedder):
    """Any server that speaks the OpenAI embeddings API, e.g. Ollama at
    http://host.docker.internal:11434/v1 with model "bge-m3"."""
    provider = "custom"

    def _client(self):
        from openai import OpenAI
        if not self.base_url:
            raise RuntimeError("Set the custom embedding server URL in Settings.")
        if not self.model:
            raise RuntimeError("Set the custom embedding model name in Settings.")
        # many local servers need no key, but the client insists on one
        return OpenAI(api_key=self.api_key or "not-needed", base_url=self.base_url)


_CLASSES = {"local": LocalEmbedder, "gemini": GeminiEmbedder, "openai": OpenAIEmbedder, "custom": CustomEmbedder}
_KEY_FOR = {"gemini": "gemini_api_key", "openai": "openai_api_key", "custom": "custom_embed_api_key"}


def get_embedder(cfg: dict) -> Embedder:
    """cfg from settings_store.embed_config()."""
    provider = (cfg.get("provider") or "local").lower()
    if provider not in _CLASSES:
        raise ValueError(f"Unknown embedding provider: {provider}")
    model = (cfg.get("model") or "").strip() or DEFAULT_MODELS[provider]
    try:
        dims = int(cfg.get("dimensions") or 0) or None
    except (TypeError, ValueError):
        dims = None
    return _CLASSES[provider](
        model=model,
        dimensions=dims,
        api_key=cfg.get(_KEY_FOR.get(provider, ""), "") or "",
        base_url=cfg.get("base_url") or "",
    )


def active_embedder(db) -> Embedder:
    from ..settings_store import embed_config
    return get_embedder(embed_config(db))

