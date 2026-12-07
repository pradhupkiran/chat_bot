"""Sending files: provider payloads, size/type checks, AI attachment choice."""
import base64
import types

import pytest

from app.agent.reply import pick_attachment
from app.whatsapp import media
from app.whatsapp.cloud_api import CloudApiProvider
from app.whatsapp.web_bridge import WebBridgeProvider


class _Resp:
    def __init__(self, data, status_code=200):
        self._data = data
        self.status_code = status_code
        self.text = str(data)

    def raise_for_status(self):
        pass

    def json(self):
        return self._data


@pytest.fixture
def pdf(tmp_path):
    f = tmp_path / "brochure.pdf"
    f.write_bytes(b"%PDF-1.4 brochure")
    return str(f)


def test_bridge_sends_base64_media(monkeypatch, pdf):
    seen = {}

    def post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, json=json, headers=headers)
        return _Resp({"id": "WA1"})

    monkeypatch.setattr("app.whatsapp.web_bridge.httpx.post", post)
    p = WebBridgeProvider({"bridge_url": "http://wa-bridge:3001/", "bridge_token": "tok"})
    assert p.send_media("+919847000001", pdf, "application/pdf", "brochure.pdf", "Here you go") == \
        {"wa_message_id": "WA1", "status": "sent"}
    assert seen["url"] == "http://wa-bridge:3001/send"
    assert seen["json"]["jid"] == "919847000001@s.whatsapp.net"
    assert seen["json"]["text"] == "Here you go"
    assert base64.b64decode(seen["json"]["media"]["data"]) == b"%PDF-1.4 brochure"
    assert seen["json"]["media"]["filename"] == "brochure.pdf"
    assert seen["headers"] == {"x-bridge-token": "tok"}


def test_bridge_errors_are_readable(monkeypatch):
    p = WebBridgeProvider({"bridge_url": "http://wa-bridge:3001", "bridge_token": "tok"})
    monkeypatch.setattr("app.whatsapp.web_bridge.httpx.post", lambda *a, **k: _Resp({"error": "not connected"}, 409))
    with pytest.raises(RuntimeError, match="not linked"):
        p.send_text("+91", "hi")
    monkeypatch.setattr("app.whatsapp.web_bridge.httpx.post", lambda *a, **k: _Resp({"error": "empty media"}, 400))
    with pytest.raises(RuntimeError, match="400: empty media"):
        p.send_text("+91", "hi")


def test_cloud_uploads_then_sends_document_or_image(monkeypatch, pdf, tmp_path):
    calls = []

    def post(url, json=None, headers=None, data=None, files=None, timeout=None):
        calls.append({"url": url, "json": json, "data": data, "files": files})
        return _Resp({"id": "MEDIA9"} if url.endswith("/media") else {"messages": [{"id": "wamid.1"}]})

    monkeypatch.setattr("app.whatsapp.cloud_api.httpx.post", post)
    p = CloudApiProvider({"meta_phone_number_id": "PN", "meta_access_token": "T"})
    assert p.send_media("+919847000001", pdf, "application/pdf", "brochure.pdf", "cap")["wa_message_id"] == "wamid.1"
    assert calls[0]["url"].endswith("/PN/media") and calls[0]["data"]["type"] == "application/pdf"
    sent = calls[1]["json"]
    assert sent["type"] == "document" and sent["to"] == "919847000001"
    assert sent["document"] == {"id": "MEDIA9", "filename": "brochure.pdf", "caption": "cap"}

    img = tmp_path / "offer.jpg"
    img.write_bytes(b"jpg")
    calls.clear()
    p.send_media("+919847000001", str(img), "image/jpeg", "offer.jpg")
    assert calls[1]["json"]["type"] == "image" and calls[1]["json"]["image"] == {"id": "MEDIA9"}


def test_check_sendable(tmp_path, pdf):
    media.check_sendable(pdf, "brochure.pdf", "application/pdf", "web")
    with pytest.raises(ValueError, match="missing"):
        media.check_sendable(str(tmp_path / "nope.pdf"), "nope.pdf", "application/pdf", "web")
    exe = tmp_path / "x.exe"
    exe.write_bytes(b"MZ")
    with pytest.raises(ValueError, match="can't send"):
        media.check_sendable(str(exe), "x.exe", "application/octet-stream", "web")
    big = tmp_path / "big.png"
    big.write_bytes(b"0" * (media.MAX_IMAGE_BYTES + 1))
    with pytest.raises(ValueError, match="5 MB"):
        media.check_sendable(str(big), "big.png", "image/png", "cloud")


def test_document_size_limit_depends_on_mode(tmp_path, monkeypatch):
    f = tmp_path / "huge.pdf"
    f.write_bytes(b"x")
    monkeypatch.setattr(media.os.path, "getsize", lambda p: 30 * 1024 * 1024)
    with pytest.raises(ValueError, match="25 MB"):
        media.check_sendable(str(f), "huge.pdf", "application/pdf", "web")
    media.check_sendable(str(f), "huge.pdf", "application/pdf", "cloud")  # 100 MB limit there


def test_guess_mime():
    assert media.guess_mime("a.pdf") == "application/pdf"
    assert media.guess_mime("a.jpg", "application/octet-stream") == "image/jpeg"
    assert media.guess_mime("a.bin", "image/png") == "image/png"


def test_ai_can_only_attach_shareable_files():
    shareable = {"Brochure 2026.pdf": object(), "price-list.jpg": object()}
    assert pick_attachment("Brochure 2026.pdf", shareable) == "Brochure 2026.pdf"
    assert pick_attachment(" brochure 2026.PDF ", shareable) == "Brochure 2026.pdf"
    assert pick_attachment("secret-costs.xlsx", shareable) == ""
    assert pick_attachment("", shareable) == ""
    assert pick_attachment(None, shareable) == ""
    assert pick_attachment(["x"], shareable) == ""


def test_prompt_lists_shareable_files():
    from app.agent.prompt import build_user, build_system
    u = build_user({}, [], [], "send brochure", ["Brochure 2026.pdf"])
    assert "SHAREABLE FILES: Brochure 2026.pdf" in u
    assert "SHAREABLE FILES: (none)" in build_user({}, [], [], "hi")
    assert '"attach"' in build_system()
