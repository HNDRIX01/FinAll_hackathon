"""Deterministic CSV/XLSX reading (no LLM). Returns header-normalized string rows."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime

from app.core.errors import ValidationFailed

MAX_ROWS = 20_000


def _norm_header(h: object) -> str:
    return str(h or "").strip().lower().replace(" ", "_")


def _cell_to_str(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def read_csv(content: bytes) -> list[dict[str, str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValidationFailed("CSV must be UTF-8 encoded text") from None
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    rows = list(reader)
    return _rows_to_dicts(rows)


def read_xlsx(content: bytes) -> list[dict[str, str]]:
    from openpyxl import load_workbook

    try:
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001 - any parse failure is a user-facing validation error
        raise ValidationFailed("Could not read XLSX workbook") from None
    ws = wb.worksheets[0]
    rows = [[_cell_to_str(c) for c in r] for r in ws.iter_rows(values_only=True)]
    wb.close()
    return _rows_to_dicts(rows)


def _rows_to_dicts(rows: list[list]) -> list[dict[str, str]]:
    rows = [r for r in rows if any(str(c).strip() for c in r)]
    if not rows:
        raise ValidationFailed("File contains no rows")
    header = [_norm_header(h) for h in rows[0]]
    if len(set(header)) != len(header):
        raise ValidationFailed("Duplicate column names in header")
    if len(rows) - 1 > MAX_ROWS:
        raise ValidationFailed(f"Too many rows (max {MAX_ROWS})")
    out = []
    for r in rows[1:]:
        out.append({header[i]: _cell_to_str(r[i]) if i < len(r) else "" for i in range(len(header))})
    return out
