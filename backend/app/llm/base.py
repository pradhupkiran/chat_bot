from __future__ import annotations
from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Minimal interface every chat provider implements."""

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    @abstractmethod
    def complete(self, system: str, user: str, max_tokens: int = 1024) -> str:
        """Return the assistant's text for a single-turn system+user prompt."""
        raise NotImplementedError


def get_provider(cfg: dict) -> LLMProvider:
    """cfg from settings_store.llm_config()."""
    provider = (cfg.get("provider") or "claude").lower()
    model = cfg.get("model") or ""
    if provider == "claude":
        from .claude import ClaudeProvider
        return ClaudeProvider(cfg.get("anthropic_api_key", ""), model or "claude-sonnet-5-5")
    if provider == "gemini":
        from .gemini import GeminiProvider
        return GeminiProvider(cfg.get("gemini_api_key", ""), model or "gemini-2.5-flash")
    if provider == "openai":
        from .openai_provider import OpenAIProvider
        return OpenAIProvider(cfg.get("openai_api_key", ""), model or "gpt-4o-mini")
    raise ValueError(f"Unknown LLM provider: {provider}")
