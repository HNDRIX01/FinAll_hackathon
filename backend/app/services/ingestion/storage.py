"""Private document storage (local directory interface; swappable for an object store).

Files are stored by merchant and SHA-256, outside any public/static path. File type
is detected from content signatures, not from the client-declared name or MIME."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import PayloadTooLarge, ValidationFailed

SIGNATURES = [
    (b"%PDF-", "application/pdf", "pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"PK\x03\x04", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
]


def sniff(content: bytes, filename: str) -> tuple[str, str]:
    """Return (mime_type, ext). CSV is accepted only if it decodes as UTF-8 text."""
    for magic, mime, ext in SIGNATURES:
        if content.startswith(magic):
            if ext == "xlsx" and not filename.lower().endswith(".xlsx"):
                raise ValidationFailed("ZIP container accepted only as .xlsx workbook")
            return mime, ext
    if filename.lower().endswith(".csv"):
        try:
            content[:65536].decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValidationFailed("CSV file is not valid UTF-8 text") from None
        if b"\x00" in content[:65536]:
            raise ValidationFailed("CSV file contains binary data")
        return "text/csv", "csv"
    raise ValidationFailed("Unsupported file type: upload PDF, PNG, JPEG, CSV or XLSX")


def safe_filename(name: str) -> str:
    base = Path(name or "upload").name
    return re.sub(r"[^A-Za-z0-9._-]+", "_", base)[:120] or "upload"


def check_size(content: bytes) -> None:
    limit = get_settings().max_upload_bytes
    if len(content) > limit:
        raise PayloadTooLarge(f"File exceeds {limit // (1024 * 1024)} MB limit")
    if not content:
        raise ValidationFailed("Empty file")


def count_pdf_pages(content: bytes) -> int:
    # Lightweight structural count (no rendering); adequate for a size/page guard.
    return max(1, len(re.findall(rb"/Type\s*/Page(?!s)", content)))


def store(merchant_id: int, sha256: str, ext: str, content: bytes) -> str:
    root = Path(get_settings().storage_dir)
    key = f"merchant_{merchant_id}/{sha256}.{ext}"
    path = root / key
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(content)
    return key


def sha256_hex(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
