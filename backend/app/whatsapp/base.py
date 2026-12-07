from __future__ import annotations
from abc import ABC, abstractmethod


class WhatsAppProvider(ABC):
    @abstractmethod
    def send_text(self, to: str, text: str) -> dict:
        """Send a free-text message. Returns {wa_message_id, status}."""
        raise NotImplementedError

    @abstractmethod
    def send_template(self, to: str, template_name: str, language: str, params: list[str]) -> dict:
        """Send an approved template (needed on Cloud API outside the 24h window)."""
        raise NotImplementedError

    @abstractmethod
    def send_media(self, to: str, path: str, mime: str, filename: str, caption: str = "") -> dict:
        """Send a file: images show inline, anything else as a document. Returns {wa_message_id, status}."""
        raise NotImplementedError


def get_wa_provider(cfg: dict) -> WhatsAppProvider:
    """cfg from settings_store.wa_config()."""
    provider = (cfg.get("provider") or "web").lower()
    if provider == "cloud":
        from .cloud_api import CloudApiProvider
        return CloudApiProvider(cfg)
    from .web_bridge import WebBridgeProvider
    return WebBridgeProvider(cfg)
