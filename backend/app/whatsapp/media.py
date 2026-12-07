"""What can be sent as a WhatsApp attachment, and how it is labelled."""
from __future__ import annotations

import mimetypes
import os

# WhatsApp limits: images 5 MB; documents 100 MB (Cloud API). QR mode moves the file
# through the bridge as base64, so documents are kept to 25 MB there.
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
DOC_EXTS = {".pdf", ".docx", ".xlsx", ".xls", ".doc", ".pptx", ".txt", ".csv"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_DOC_BYTES_QR = 25 * 1024 * 1024
MAX_DOC_BYTES_CLOUD = 100 * 1024 * 1024


def guess_mime(filename: str, given: str = "") -> str:
    if given and given != "application/octet-stream":
        return given
    return mimetypes.guess_type(filename)[0] or "application/octet-stream"


def is_image(mime: str) -> bool:
    return mime in IMAGE_TYPES


def check_sendable(path: str, filename: str, mime: str, provider: str) -> None:
    """Raise ValueError with a clear message if WhatsApp won't take this file."""
    if not os.path.exists(path):
        raise ValueError("The file is missing on the server (was it deleted?)")
    size = os.path.getsize(path)
    ext = os.path.splitext(filename)[1].lower()
    if is_image(mime):
        if size > MAX_IMAGE_BYTES:
            raise ValueError("Images must be 5 MB or smaller for WhatsApp")
        return
    if ext not in DOC_EXTS and mime != "application/pdf":
        raise ValueError(f"WhatsApp can't send '{ext or mime}' files. Use PDF, Word, Excel, or a JPG/PNG image.")
    limit = MAX_DOC_BYTES_CLOUD if provider == "cloud" else MAX_DOC_BYTES_QR
    if size > limit:
        raise ValueError(f"Files must be {limit // (1024 * 1024)} MB or smaller in this WhatsApp mode")
