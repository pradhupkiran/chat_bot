"""Embedding providers (rag/embed.py) — SDKs are faked, no network or keys needed."""
import sys
import types

import pytest

from app.config import settings
from app.rag import embed
from app.rag.embed import get_embedder


def test_default_is_local_e5_and_key_matches_migration_backfill():
    e = get_embedder({})
    assert e.provider == "local"
    assert e.model == settings.embed_model
    # migration 0002 tags already-indexed documents with exactly this key
    assert e.key == f"local:{settings.embed_model}:default"


def test_provider_defaults_and_keys():
    g = get_embedder({"provider": "gemini", "gemini_api_key": "k"})
    assert (g.model, g.dimensions) == ("gemini-embedding-001", None)
    o = get_embedder({"provider": "openai", "model": "text-embedding-3-large", "dimensions": "768"})
    assert o.dimensions == 768 and o.key == "openai:text-embedding-3-large:768"
    c = get_embedder({"provider": "custom", "model": "bge-m3", "base_url": "http://x:11434/v1/"})
    assert c.key == "custom:bge-m3:default:http://x:11434/v1"  # server is part of the key


def test_local_ignores_dimensions():
    assert get_embedder({"provider": "local", "dimensions": 256}).dimensions is None


def test_unknown_provider():
    with pytest.raises(ValueError):
        get_embedder({"provider": "claude"})  # Anthropic has no embeddings API


class _Recorder(embed.Embedder):
    provider = "fake"

    def __init__(self, model):
        super().__init__(model)
        self.calls = []

    def _embed(self, texts, query):
        self.calls.append((list(texts), query))
        return [[float(len(t))] for t in texts]


def test_e5_prefixes_and_batching():
    e = _Recorder("intfloat/multilingual-e5-large")
    vecs = e.embed_documents([f"t{i}" for i in range(embed.BATCH + 5)])
    assert len(vecs) == embed.BATCH + 5
    assert [len(c[0]) for c in e.calls] == [embed.BATCH, 5]
    assert e.calls[0][0][0] == "passage: t0" and e.calls[0][1] is False
    e.embed_query("price?")
    assert e.calls[-1] == (["query: price?"], True)


def test_no_prefix_for_other_models():
    e = _Recorder("text-embedding-3-small")
    e.embed_documents(["a"])
    e.embed_query("b")
    assert e.calls == [(["a"], False), (["b"], True)]


def test_gemini_calls_api_with_task_type_and_size(monkeypatch):
    seen = {}
    fake = types.SimpleNamespace(
        configure=lambda api_key: seen.setdefault("key", api_key),
        embed_content=lambda **kw: seen.setdefault("kw", kw) and {"embedding": [[0.1, 0.2]] * len(kw["content"])},
    )
    import google  # namespace package; `import google.generativeai as g` reads this attribute
    monkeypatch.setitem(sys.modules, "google.generativeai", fake)
    monkeypatch.setattr(google, "generativeai", fake, raising=False)
    e = get_embedder({"provider": "gemini", "gemini_api_key": "gk", "dimensions": 768})
    assert e.embed_query("hello") == [0.1, 0.2]
    assert seen["key"] == "gk"
    assert seen["kw"]["model"] == "models/gemini-embedding-001"
    assert seen["kw"]["task_type"] == "retrieval_query"
    assert seen["kw"]["output_dimensionality"] == 768


def test_gemini_needs_key():
    with pytest.raises(RuntimeError, match="Gemini API key"):
        get_embedder({"provider": "gemini"}).embed_query("x")


class _FakeOpenAI:
    last = {}

    def __init__(self, api_key=None, base_url=None):
        _FakeOpenAI.last = {"api_key": api_key, "base_url": base_url}
        self.embeddings = self

    def create(self, **kw):
        _FakeOpenAI.last["kw"] = kw
        data = [types.SimpleNamespace(index=i, embedding=[float(i)]) for i in range(len(kw["input"]))]
        return types.SimpleNamespace(data=list(reversed(data)))  # out of order on purpose


def test_openai_passes_dimensions_only_when_set(monkeypatch):
    import openai
    monkeypatch.setattr(openai, "OpenAI", _FakeOpenAI)
    e = get_embedder({"provider": "openai", "openai_api_key": "ok"})
    assert e.embed_documents(["a", "b", "c"]) == [[0.0], [1.0], [2.0]]  # re-sorted by index
    assert "dimensions" not in _FakeOpenAI.last["kw"]
    get_embedder({"provider": "openai", "openai_api_key": "ok", "dimensions": 512}).embed_query("q")
    assert _FakeOpenAI.last["kw"]["dimensions"] == 512


def test_custom_server_uses_base_url_and_works_without_key(monkeypatch):
    import openai
    monkeypatch.setattr(openai, "OpenAI", _FakeOpenAI)
    e = get_embedder({"provider": "custom", "model": "bge-m3", "base_url": "http://host.docker.internal:11434/v1"})
    e.embed_query("q")
    assert _FakeOpenAI.last["base_url"] == "http://host.docker.internal:11434/v1"
    assert _FakeOpenAI.last["api_key"] == "not-needed"
    assert _FakeOpenAI.last["kw"]["model"] == "bge-m3"


def test_custom_server_needs_url_and_model():
    with pytest.raises(RuntimeError, match="URL"):
        get_embedder({"provider": "custom", "model": "m"}).embed_query("q")
    with pytest.raises(RuntimeError, match="model"):
        get_embedder({"provider": "custom", "base_url": "http://x/v1"}).embed_query("q")
