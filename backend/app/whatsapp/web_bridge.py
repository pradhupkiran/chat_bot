"""Talks to the Node 'wa-bridge' service (Baileys / QR-linked number)."""
import base64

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

    def _send(self, payload: dict, timeout: float) -> dict:
        try:
            r = httpx.post(f"{self.base}/send", json=payload, headers=self._headers(), timeout=timeout)
        except httpx.HTTPError as e:
            raise RuntimeError(f"WhatsApp bridge not reachable ({e.__class__.__name__})") from e
        if r.status_code == 409:
            raise RuntimeError("WhatsApp is not linked - Settings → Show QR to link a number")
        if r.status_code >= 400:
            try:
                detail = r.json().get("error") or r.text
            except ValueError:
                detail = r.text
            raise RuntimeError(f"WhatsApp bridge error {r.status_code}: {str(detail)[:200]}")
        return {"wa_message_id": r.json().get("id", ""), "status": "sent"}

    def send_text(self, to: str, text: str) -> dict:
        return self._send({"jid": self._to_jid(to), "text": text}, timeout=30)

    def send_media(self, to: str, path: str, mime: str, filename: str, caption: str = "") -> dict:
        with open(path, "rb") as f:
            data = base64.b64encode(f.read()).decode()
        return self._send({"jid": self._to_jid(to), "text": caption,
                           "media": {"data": data, "mimetype": mime, "filename": filename}}, timeout=120)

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
