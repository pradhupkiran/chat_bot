"""Extract plain text from uploaded knowledge-base files."""
from pathlib import Path


def extract_text(path: str, mime: str = "") -> str:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".pdf":
        return _pdf(p)
    if ext in (".docx",):
        return _docx(p)
    if ext in (".xlsx", ".xlsm"):
        return _xlsx(p)
    # txt, csv, md, faq, anything else: read as text
    return p.read_text(encoding="utf-8", errors="ignore")


def _pdf(p: Path) -> str:
    from pypdf import PdfReader
    reader = PdfReader(str(p))
    return "\n\n".join((page.extract_text() or "") for page in reader.pages)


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
