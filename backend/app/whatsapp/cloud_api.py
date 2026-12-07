"""Meta WhatsApp Business Cloud API provider."""
import httpx
from .base import WhatsAppProvider

GRAPH = "https://graph.facebook.com/v21.0"


class CloudApiProvider(WhatsAppProvider):
    def __init__(self, cfg: dict):
        self.phone_id = cfg["meta_phone_number_id"]
        self.token = cfg["meta_access_token"]

    def _headers(self):
        return {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}

    def _to(self, phone: str) -> str:
        return phone.lstrip("+")

    def send_text(self, to: str, text: str) -> dict:
        payload = {
            "messaging_product": "whatsapp",
            "to": self._to(to),
            "type": "text",
            "text": {"body": text},
        }
        r = httpx.post(f"{GRAPH}/{self.phone_id}/messages", json=payload, headers=self._headers(), timeout=30)
        r.raise_for_status()
        data = r.json()
        mid = data.get("messages", [{}])[0].get("id", "")
        return {"wa_message_id": mid, "status": "sent"}

    def upload_media(self, path: str, mime: str, filename: str) -> str:
        """Upload a file to Meta and return its media id."""
        with open(path, "rb") as f:
            r = httpx.post(
                f"{GRAPH}/{self.phone_id}/media",
                headers={"Authorization": f"Bearer {self.token}"},
                data={"messaging_product": "whatsapp", "type": mime},
                files={"file": (filename, f, mime)},
                timeout=120,
            )
        r.raise_for_status()
        return r.json()["id"]

    def send_media(self, to: str, path: str, mime: str, filename: str, caption: str = "") -> dict:
        from .media import is_image
        media_id = self.upload_media(path, mime, filename)
        if is_image(mime):
            kind, body = "image", {"id": media_id}
        else:
            kind, body = "document", {"id": media_id, "filename": filename}
        if caption:
            body["caption"] = caption
        payload = {"messaging_product": "whatsapp", "to": self._to(to), "type": kind, kind: body}
        r = httpx.post(f"{GRAPH}/{self.phone_id}/messages", json=payload, headers=self._headers(), timeout=30)
        r.raise_for_status()
        mid = r.json().get("messages", [{}])[0].get("id", "")
        return {"wa_message_id": mid, "status": "sent"}

    def send_template(self, to: str, template_name: str, language: str, params: list[str]) -> dict:
        components = []
        if params:
            components = [{
                "type": "body",
                "parameters": [{"type": "text", "text": p} for p in params],
            }]
        payload = {
            "messaging_product": "whatsapp",
            "to": self._to(to),
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language or "en"},
                "components": components,
            },
        }
        r = httpx.post(f"{GRAPH}/{self.phone_id}/messages", json=payload, headers=self._headers(), timeout=30)
        r.raise_for_status()
        data = r.json()
        mid = data.get("messages", [{}])[0].get("id", "")
        return {"wa_message_id": mid, "status": "sent"}
