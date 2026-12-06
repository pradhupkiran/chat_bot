"""Talks to the Node 'wa-bridge' service (Baileys / QR-linked number)."""
import httpx
from .base import WhatsAppProvider


class WebBridgeProvider(WhatsAppProvider):
    def __init__(self, cfg: dict):
        self.base = cfg["bridge_url"].rstrip("/")
        self.token = cfg["bridge_token"]

    def _headers(self):
        return {"x-bridge-token": self.token}

    def _to_jid(self, phone: str) -> str:
        return phone.lstrip("+") + "@s.whatsapp.net"

    def send_text(self, to: str, text: str) -> dict:
        r = httpx.post(
            f"{self.base}/send",
            json={"jid": self._to_jid(to), "text": text},
            headers=self._headers(),
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        return {"wa_message_id": data.get("id", ""), "status": "sent"}

    def send_template(self, to: str, template_name: str, language: str, params: list[str]) -> dict:
        # QR mode has no real templates — just send the rendered text
        return self.send_text(to, " ".join(params) if params else template_name)

    def status(self) -> dict:
        r = httpx.get(f"{self.base}/status", headers=self._headers(), timeout=15)
        r.raise_for_status()
        return r.json()

    def qr(self) -> dict:
        r = httpx.get(f"{self.base}/qr", headers=self._headers(), timeout=15)
        r.raise_for_status()
        return r.json()

    def logout(self) -> dict:
        r = httpx.post(f"{self.base}/logout", headers=self._headers(), timeout=15)
        r.raise_for_status()
        return r.json()
