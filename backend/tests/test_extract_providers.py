"""Document extraction (rag/extract.py) — AI providers are faked."""
import io
import sys
import types

import pytest
from fastapi import HTTPException

from app.rag import extract
from app.rag.extract import extract_document, get_extractor, looks_scanned, split_pdf


def _blank_pdf(pages: int) -> bytes:
    from pypdf import PdfWriter
    w = PdfWriter()
    for _ in range(pages):
        w.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


class _FakeAI:
    label = "fake / m"

    def __init__(self):
        self.calls = []

    def extract(self, data, mime):
        self.calls.append(mime)
        return "AI TEXT"

    def extract_pdf(self, data):
        self.calls.append("pdf")
        return "AI PDF TEXT"


@pytest.fixture
def fake_ai(monkeypatch):
    ai = _FakeAI()
    monkeypatch.setattr(extract, "get_extractor", lambda cfg: ai)
    return ai


def test_looks_scanned():
    assert looks_scanned("", 3) is True
    assert looks_scanned("x" * 100, 3) is True
    assert looks_scanned("Price list " * 50, 2) is False


def test_split_pdf_into_parts_of_five_pages():
    from pypdf import PdfReader
    parts = split_pdf(_blank_pdf(12))
    assert [len(PdfReader(io.BytesIO(p)).pages) for p in parts] == [5, 5, 2]


def test_text_files_always_local(tmp_path, fake_ai):
    f = tmp_path / "faq.txt"
    f.write_text("POS ₹999/month", encoding="utf-8")
    assert extract_document(str(f), "", {"provider": "gemini", "mode": "always"}) == ("POS ₹999/month", "local")
    assert fake_ai.calls == []


def test_image_needs_ai_provider(tmp_path):
    f = tmp_path / "pricelist.jpg"
    f.write_bytes(b"\xff\xd8fake")
    with pytest.raises(ValueError, match="AI extraction provider"):
        extract_document(str(f), "", {"provider": "local"})


def test_image_goes_to_ai(tmp_path, fake_ai):
    f = tmp_path / "pricelist.PNG"
    f.write_bytes(b"\x89PNGfake")
    assert extract_document(str(f), "", {"provider": "claude"}) == ("AI TEXT", "fake / m")
    assert fake_ai.calls == ["image/png"]


def test_scanned_pdf_uses_ai_in_auto_mode(tmp_path, fake_ai):
    f = tmp_path / "scan.pdf"
    f.write_bytes(_blank_pdf(2))  # no text layer, like a scan
    assert extract_document(str(f), "", {"provider": "gemini", "mode": "auto"}) == ("AI PDF TEXT", "fake / m")


def test_text_pdf_stays_local_in_auto_mode(tmp_path, fake_ai, monkeypatch):
    f = tmp_path / "brochure.pdf"
    f.write_bytes(_blank_pdf(1))
    monkeypatch.setattr(extract, "_pdf", lambda p: ("Billing software ₹9,999/year " * 20, 1))
    assert extract_document(str(f), "", {"provider": "gemini", "mode": "auto"})[1] == "local"
    assert extract_document(str(f), "", {"provider": "gemini", "mode": "always"})[1] == "fake / m"
    assert extract_document(str(f), "", {"provider": "local"})[1] == "local"


def test_extractor_defaults_and_missing_key():
    assert get_extractor({"provider": "claude", "anthropic_api_key": "k"}).model == "claude-haiku-5-5"
    assert get_extractor({"provider": "gemini", "gemini_api_key": "k", "model": "gemini-2.5-pro"}).label == "gemini / gemini-2.5-pro"
    with pytest.raises(RuntimeError, match="No API key"):
        get_extractor({"provider": "openai"})
    with pytest.raises(ValueError):
        get_extractor({"provider": "local"})


def test_claude_sends_pdf_as_document_block(monkeypatch):
    seen = {}

    class FakeAnthropic:
        def __init__(self, api_key):
            self.messages = self

        def create(self, **kw):
            seen.update(kw)
            return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text=" Malayalam വില ")])

    monkeypatch.setitem(sys.modules, "anthropic", types.SimpleNamespace(Anthropic=FakeAnthropic))
    ai = get_extractor({"provider": "claude", "anthropic_api_key": "k"})
    assert ai.extract(b"%PDF", "application/pdf") == "Malayalam വില"
    block = seen["messages"][0]["content"][0]
    assert block["type"] == "document" and block["source"]["media_type"] == "application/pdf"
    ai.extract(b"img", "image/jpeg")
    assert seen["messages"][0]["content"][0]["type"] == "image"


def test_openai_sends_pdf_as_file_and_image_as_url(monkeypatch):
    seen = {}

    class FakeOpenAI:
        def __init__(self, api_key):
            self.chat = types.SimpleNamespace(completions=self)

        def create(self, **kw):
            seen.update(kw)
            msg = types.SimpleNamespace(content="text")
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    import openai
    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    ai = get_extractor({"provider": "openai", "openai_api_key": "k"})
    ai.extract(b"%PDF", "application/pdf")
    part = seen["messages"][0]["content"][0]
    assert part["type"] == "file" and part["file"]["file_data"].startswith("data:application/pdf;base64,")
    ai.extract(b"img", "image/webp")
    assert seen["messages"][0]["content"][0]["image_url"]["url"].startswith("data:image/webp;base64,")


def test_ai_pdf_extraction_joins_parts(monkeypatch):
    ai = get_extractor({"provider": "gemini", "gemini_api_key": "k"})
    monkeypatch.setattr(ai, "extract", lambda data, mime: "page text")
    assert ai.extract_pdf(_blank_pdf(11)) == "page text\n\npage text\n\npage text"


def test_settings_validation():
    from app.api.settings import _clean
    assert _clean("embed_dimensions", "768") == 768
    assert _clean("embed_dimensions", "") is None
    for bad in [("embed_dimensions", "abc"), ("embed_dimensions", 5), ("embed_provider", "claude"),
                ("extract_mode", "sometimes"), ("embed_base_url", "localhost:11434")]:
        with pytest.raises(HTTPException):
            _clean(*bad)
