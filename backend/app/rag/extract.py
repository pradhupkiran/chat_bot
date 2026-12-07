"""Extract plain text from uploaded knowledge-base files.

Local extraction (pypdf / python-docx / openpyxl) is free and fast, but cannot
read scanned PDFs or photos, and often garbles Malayalam in PDFs. An AI
provider (Gemini, Claude or GPT) can read PDFs and images directly; which one
is used is set in Settings -> Knowledge base (see settings_store.extract_config).

    mode "auto":   AI only for images, and for PDFs where local extraction finds
                   (almost) no text, e.g. scanned brochures
    mode "always": AI for every PDF and image

Word, Excel and text files are always read locally.
"""
from __future__ import annotations

import base64
import io
from pathlib import Path

IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
PDF_PAGES_PER_CALL = 5          # keeps each AI answer well under its output limit
MIN_CHARS_PER_PAGE = 80         # below this, a PDF is treated as scanned
MAX_OUTPUT_TOKENS = 12000

DEFAULT_MODELS = {"gemini": "gemini-2.5-flash", "claude": "claude-haiku-5-5", "openai": "gpt-4o-mini"}

EXTRACT_PROMPT = (
    "Extract ALL the text from this document exactly as written. "
    "Keep the original language and script (Malayalam stays in Malayalam script, English in English). "
    "Write tables one row per line with ' | ' between cells, and keep every price, number, "
    "product name and unit exactly. Keep headings on their own lines. "
    "Do not summarise, translate, explain or add anything. Output only the extracted text. "
    "If there is no readable text, output nothing."
)


# ---------------- entry point ----------------
def extract_document(path: str, mime: str = "", cfg: dict | None = None) -> tuple[str, str]:
    """Return (text, how) where how says which extractor was used, e.g. "local" or "gemini / gemini-2.5-flash"."""
    cfg = cfg or {"provider": "local"}
    p = Path(path)
    ext = p.suffix.lower()
    use_ai = (cfg.get("provider") or "local") != "local"

    if ext in IMAGE_TYPES:
        if not use_ai:
            raise ValueError(
                "Images need an AI extraction provider: Settings → Knowledge base → Document extraction."
            )
        ai = get_extractor(cfg)
        return ai.extract(p.read_bytes(), IMAGE_TYPES[ext]), ai.label

    if ext == ".pdf":
        text, pages = _pdf(p)
        if use_ai and (cfg.get("mode") == "always" or looks_scanned(text, pages)):
            ai = get_extractor(cfg)
            return ai.extract_pdf(p.read_bytes()), ai.label
        return text, "local"

    return extract_text(path, mime), "local"


def looks_scanned(text: str, pages: int) -> bool:
    """True if a PDF gave (almost) no text locally, i.e. it is probably scanned images."""
    chars = len("".join((text or "").split()))
    return chars < MIN_CHARS_PER_PAGE * max(pages, 1)


# ---------------- local extraction ----------------
def extract_text(path: str, mime: str = "") -> str:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".pdf":
        return _pdf(p)[0]
    if ext in (".docx",):
        return _docx(p)
    if ext in (".xlsx", ".xlsm"):
        return _xlsx(p)
    # txt, csv, md, faq, anything else: read as text
    return p.read_text(encoding="utf-8", errors="ignore")


def _pdf(p: Path) -> tuple[str, int]:
    from pypdf import PdfReader
    reader = PdfReader(str(p))
    return "\n\n".join((page.extract_text() or "") for page in reader.pages), len(reader.pages)


def _docx(p: Path) -> str:
    import docx
    doc = docx.Document(str(p))
    parts = [para.text for para in doc.paragraphs]
    # keep tables as pipe rows so prices/comparisons stay intact
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            parts.append(" | ".join(cells))
    return "\n".join(parts)


def _xlsx(p: Path) -> str:
    from openpyxl import load_workbook
    wb = load_workbook(str(p), read_only=True, data_only=True)
    lines: list[str] = []
    for ws in wb.worksheets:
        lines.append(f"# Sheet: {ws.title}")
        for row in ws.iter_rows(values_only=True):
            cells = ["" if c is None else str(c) for c in row]
            if any(cells):
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def split_pdf(data: bytes, pages_per_part: int = PDF_PAGES_PER_CALL) -> list[bytes]:
    """Split a PDF into smaller PDFs of a few pages each."""
    from pypdf import PdfReader, PdfWriter
    reader = PdfReader(io.BytesIO(data))
    parts = []
    for start in range(0, len(reader.pages), pages_per_part):
        writer = PdfWriter()
        for page in reader.pages[start:start + pages_per_part]:
            writer.add_page(page)
        buf = io.BytesIO()
        writer.write(buf)
        parts.append(buf.getvalue())
    return parts


# ---------------- AI extraction ----------------
class AIExtractor:
    provider = ""

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise RuntimeError(f"No API key saved for {self.provider} (Settings → API keys).")
        self.api_key = api_key
        self.model = model

    @property
    def label(self) -> str:
        return f"{self.provider} / {self.model}"

    def extract_pdf(self, data: bytes) -> str:
        texts = [self.extract(part, "application/pdf") for part in split_pdf(data)]
        return "\n\n".join(t for t in texts if t.strip())

    def extract(self, data: bytes, mime: str) -> str:
        raise NotImplementedError


class GeminiExtractor(AIExtractor):
    provider = "gemini"
    INLINE_LIMIT = 18 * 1024 * 1024  # bigger files go through the File API

    def extract(self, data, mime):
        import google.generativeai as genai
        genai.configure(api_key=self.api_key)
        if len(data) > self.INLINE_LIMIT:
            part = genai.upload_file(io.BytesIO(data), mime_type=mime)
        else:
            part = {"mime_type": mime, "data": data}
        resp = genai.GenerativeModel(self.model).generate_content(
            [part, EXTRACT_PROMPT],
            generation_config={"max_output_tokens": MAX_OUTPUT_TOKENS, "temperature": 0},
        )
        try:
            return (resp.text or "").strip()
        except ValueError:  # no text part, e.g. a blank page or a blocked response
            return ""


class ClaudeExtractor(AIExtractor):
    provider = "claude"

    def extract(self, data, mime):
        import anthropic
        b64 = base64.standard_b64encode(data).decode()
        kind = "document" if mime == "application/pdf" else "image"
        resp = anthropic.Anthropic(api_key=self.api_key).messages.create(
            model=self.model,
            max_tokens=MAX_OUTPUT_TOKENS,
            messages=[{"role": "user", "content": [
                {"type": kind, "source": {"type": "base64", "media_type": mime, "data": b64}},
                {"type": "text", "text": EXTRACT_PROMPT},
            ]}],
        )
        return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()


class OpenAIExtractor(AIExtractor):
    provider = "openai"

    def extract(self, data, mime):
        from openai import OpenAI
        url = f"data:{mime};base64,{base64.b64encode(data).decode()}"
        if mime == "application/pdf":
            part = {"type": "file", "file": {"filename": "document.pdf", "file_data": url}}
        else:
            part = {"type": "image_url", "image_url": {"url": url}}
        resp = OpenAI(api_key=self.api_key).chat.completions.create(
            model=self.model,
            max_completion_tokens=MAX_OUTPUT_TOKENS,
            messages=[{"role": "user", "content": [part, {"type": "text", "text": EXTRACT_PROMPT}]}],
        )
        return (resp.choices[0].message.content or "").strip()


_CLASSES = {"gemini": GeminiExtractor, "claude": ClaudeExtractor, "openai": OpenAIExtractor}
_KEY_FOR = {"gemini": "gemini_api_key", "claude": "anthropic_api_key", "openai": "openai_api_key"}


def get_extractor(cfg: dict) -> AIExtractor:
    provider = (cfg.get("provider") or "").lower()
    if provider not in _CLASSES:
        raise ValueError(f"Unknown extraction provider: {provider}")
    model = (cfg.get("model") or "").strip() or DEFAULT_MODELS[provider]
    return _CLASSES[provider](cfg.get(_KEY_FOR[provider], "") or "", model)
