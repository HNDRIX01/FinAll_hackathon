"""Deterministic money handling. All amounts are integer TND millimes (1 TND = 1000).

Never use binary floats for money. Local formats such as ``1 250,500 DT`` are
normalized deterministically; ambiguous separators raise an error so the value
goes to human review instead of being guessed."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

MILLIMES_PER_TND = 1000
SUPPORTED_CURRENCY = "TND"

_TND_TOKENS = ("tnd", "dt", "د.ت", "dinars", "dinar", "millimes")
_FOREIGN_TOKENS = ("eur", "€", "usd", "$", "£", "gbp", "mad", "dzd")
_SPACES = re.compile(r"[\s  ']")


class AmountParseError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def normalize_currency(value: str | None) -> str | None:
    """Return 'TND' for recognized dinar labels, None for empty, raise for others."""
    if value is None or not str(value).strip():
        return None
    v = str(value).strip().lower()
    if v in ("tnd", "dt", "د.ت", "dinar", "dinars", "tunisian dinar"):
        return SUPPORTED_CURRENCY
    raise AmountParseError("unsupported_currency", f"Unsupported or unknown currency: {value!r}")


def parse_amount_text(text: str) -> int:
    """Parse a human-written TND amount into integer millimes.

    Raises AmountParseError for unknown currency, invalid or ambiguous formats."""
    if text is None:
        raise AmountParseError("missing", "Amount is missing")
    raw = str(text).strip().lower()
    if not raw:
        raise AmountParseError("missing", "Amount is missing")
    for tok in _FOREIGN_TOKENS:
        if tok in raw:
            raise AmountParseError("unsupported_currency", f"Non-TND currency in amount: {text!r}")
    is_millimes = "millimes" in raw and not any(t in raw for t in ("dt", "tnd", "dinar"))
    for tok in _TND_TOKENS:
        raw = raw.replace(tok, "")
    had_space_grouping = bool(re.search(r"\d[\s  ']\d{3}", raw))
    s = _SPACES.sub("", raw)
    if s.startswith("+"):
        s = s[1:]
    if not s or s.startswith("-"):
        raise AmountParseError("invalid", f"Amount must be a positive number: {text!r}")
    if not re.fullmatch(r"[0-9.,]+", s):
        raise AmountParseError("invalid", f"Unrecognized amount format: {text!r}")

    if is_millimes:
        if not s.isdigit():
            raise AmountParseError("invalid", f"Millimes must be an integer: {text!r}")
        return int(s)

    has_comma, has_dot = "," in s, "." in s
    if has_comma and has_dot:
        dec_sep = "," if s.rfind(",") > s.rfind(".") else "."
        thou_sep = "." if dec_sep == "," else ","
        int_part, _, frac = s.rpartition(dec_sep)
        int_part = int_part.replace(thou_sep, "")
    elif has_comma or has_dot:
        sep = "," if has_comma else "."
        if s.count(sep) > 1:
            # Repeated separator: thousands grouping, integer dinars.
            groups = s.split(sep)
            if any(len(g) != 3 for g in groups[1:]):
                raise AmountParseError("invalid", f"Invalid digit grouping: {text!r}")
            int_part, frac = "".join(groups), ""
        else:
            int_part, frac = s.split(sep)
            if len(frac) == 3 and not had_space_grouping and len(int_part) <= 3:
                raise AmountParseError(
                    "ambiguous",
                    f"Ambiguous separator in {text!r}: could be thousands or millimes; review required",
                )
    else:
        int_part, frac = s, ""

    if not int_part:
        int_part = "0"
    if not int_part.isdigit() or (frac and not frac.isdigit()):
        raise AmountParseError("invalid", f"Unrecognized amount format: {text!r}")
    if len(frac) > 3:
        raise AmountParseError("invalid", f"More than 3 decimal places (millimes) in {text!r}")
    try:
        value = Decimal(f"{int_part}.{frac or '0'}") * MILLIMES_PER_TND
    except InvalidOperation as exc:  # pragma: no cover - guarded by regex
        raise AmountParseError("invalid", f"Unrecognized amount: {text!r}") from exc
    millimes = int(value)
    if millimes <= 0:
        raise AmountParseError("invalid", f"Amount must be positive: {text!r}")
    return millimes


def parse_document_amount(text: str, *, tnd_document: bool) -> tuple[int, str | None]:
    """Parse an amount written on a TND document.

    TND has three decimal places, so on a document explicitly in dinars (DT/TND) a single
    separator followed by exactly three digits ("250,000", "250.000") is read as
    dinars + millimes under a documented convention. This is never silent: a warning is
    returned so the row is reviewed, and the caller cross-checks line sums/totals.
    Non-TND or unlabeled documents keep the strict behaviour (ambiguous -> error)."""
    try:
        return parse_amount_text(text), None
    except AmountParseError as exc:
        if exc.code != "ambiguous" or not tnd_document:
            raise
    s = _SPACES.sub("", str(text).lower())
    for tok in _TND_TOKENS:
        s = s.replace(tok, "")
    sep = "," if "," in s else "."
    int_part, frac = s.split(sep)
    millimes = int(int_part or "0") * MILLIMES_PER_TND + int(frac)
    if millimes <= 0:
        raise AmountParseError("invalid", f"Amount must be positive: {text!r}")
    return millimes, (f"Amount {text!r} read as {format_tnd(millimes)} under the TND three-decimal "
                      "convention; confirm during review")


def parse_millimes_field(value) -> int:
    """Strict integer-millimes field (CSV/partner records)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise AmountParseError("missing", "Amount is missing")
    if isinstance(value, bool):
        raise AmountParseError("invalid", "Amount must be an integer number of millimes")
    if isinstance(value, int):
        result = value
    elif isinstance(value, float):
        if not value.is_integer():
            raise AmountParseError("invalid", "Millimes must be an integer (no fractional millimes)")
        result = int(value)
    else:
        s = str(value).strip()
        if not re.fullmatch(r"-?\d+", s):
            raise AmountParseError("invalid", f"Millimes must be an integer: {value!r}")
        result = int(s)
    if result < 0:
        raise AmountParseError("invalid", "Amount must be nonnegative")
    return result


def format_tnd(millimes: int | None) -> str:
    if millimes is None:
        return "n/a"
    sign = "-" if millimes < 0 else ""
    m = abs(int(millimes))
    dinars, rest = divmod(m, MILLIMES_PER_TND)
    return f"{sign}{dinars:,}".replace(",", " ") + f",{rest:03d} TND"
