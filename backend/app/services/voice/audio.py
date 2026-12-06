"""Server-side audio checks (D44): container sniffing, size and duration bounds. No transcoding and no storage:
the bytes are sent inline to the provider and discarded with the request."""

from __future__ import annotations

import struct

from app.core.errors import PayloadTooLarge, ValidationFailed

MIN_BYTES = 2048


def sniff(content: bytes) -> str:
    """Return the MIME type to send to the model, from the file's own bytes (never the browser's claim)."""
    if content[:4] == b"\x1aE\xdf\xa3":
        return "audio/webm"
    if content[:4] == b"OggS":
        return "audio/ogg"
    if content[4:8] == b"ftyp":
        return "audio/mp4"
    if content[:4] == b"RIFF" and content[8:12] == b"WAVE":
        return "audio/wav"
    if content[:3] == b"ID3":
        return "audio/mpeg"
    if len(content) > 2 and content[0] == 0xFF and (content[1] & 0xF6) == 0xF0:
        return "audio/aac"  # ADTS
    if len(content) > 2 and content[0] == 0xFF and (content[1] & 0xE0) == 0xE0:
        return "audio/mpeg"
    raise ValidationFailed("This recording format is not supported. Record again in the app, or upload a WebM, "
                           "Ogg, M4A, MP3 or WAV file.", code="unsupported_audio")


def _wav_seconds(b: bytes) -> float | None:
    i, byte_rate, data = 12, None, None
    while i + 8 <= len(b):
        cid, size = b[i:i + 4], struct.unpack("<I", b[i + 4:i + 8])[0]
        if cid == b"fmt " and size >= 16:
            byte_rate = struct.unpack("<I", b[i + 16:i + 20])[0]
        elif cid == b"data":
            data = min(size, len(b) - i - 8)
            break
        i += 8 + size + (size & 1)
    return data / byte_rate if byte_rate and data is not None else None


def _ogg_seconds(b: bytes) -> float | None:
    if b"OpusHead" not in b[:200]:
        return None
    last = b.rfind(b"OggS")
    if last < 0 or last + 14 > len(b):
        return None
    granule = struct.unpack("<q", b[last + 6:last + 14])[0]
    return granule / 48000 if granule > 0 else None


def _mp4_seconds(b: bytes) -> float | None:
    i = b.find(b"mvhd")
    if i < 0 or i + 32 > len(b):
        return None
    version = b[i + 4]
    if version == 1:
        timescale, duration = struct.unpack(">IQ", b[i + 24:i + 36])
    else:
        timescale, duration = struct.unpack(">II", b[i + 16:i + 24])
    return duration / timescale if timescale else None


def _ebml_size(b: bytes, i: int) -> tuple[int, int]:
    first = b[i]
    length = 1
    mask = 0x80
    while length <= 8 and not first & mask:
        mask >>= 1
        length += 1
    value = first & (mask - 1)
    for k in range(1, length):
        value = (value << 8) | b[i + k]
    return value, length


def _webm_seconds(b: bytes) -> float | None:
    """Segment Info Duration (0x4489) × TimecodeScale (0x2AD7B1). Chrome's MediaRecorder usually omits it."""
    i = b.find(b"\x44\x89")
    if i < 0 or i + 3 > len(b):
        return None
    size, n = _ebml_size(b, i + 2)
    raw = b[i + 2 + n:i + 2 + n + size]
    if size == 4:
        duration = struct.unpack(">f", raw)[0]
    elif size == 8:
        duration = struct.unpack(">d", raw)[0]
    else:
        return None
    scale = 1_000_000
    j = b.find(b"\x2a\xd7\xb1")
    if 0 <= j < i:
        s, m = _ebml_size(b, j + 3)
        scale = int.from_bytes(b[j + 3 + m:j + 3 + m + s], "big") or scale
    seconds = duration * scale / 1e9
    return seconds if seconds > 0 else None


def duration_seconds(content: bytes, mime: str) -> float | None:
    try:
        return {"audio/wav": _wav_seconds, "audio/ogg": _ogg_seconds, "audio/mp4": _mp4_seconds,
                "audio/webm": _webm_seconds}.get(mime, lambda _b: None)(content)
    except (struct.error, IndexError, ValueError):
        return None


def check(content: bytes, *, max_bytes: int, max_seconds: int, unknown_duration_max_bytes: int) -> tuple[str, float | None]:
    if len(content) > max_bytes:
        raise PayloadTooLarge(f"The recording is larger than {max_bytes // (1024 * 1024)} MB")
    if len(content) < MIN_BYTES:
        raise ValidationFailed("The recording is empty or too short. Record again and speak for a few seconds.",
                               code="empty_audio")
    mime = sniff(content)
    seconds = duration_seconds(content, mime)
    if seconds is not None:
        if seconds < 0.5:
            raise ValidationFailed("The recording is too short. Record again and speak for a few seconds.",
                                   code="empty_audio")
        if seconds > max_seconds + 5:
            raise ValidationFailed(f"The recording is longer than {max_seconds} seconds. Record a shorter clip.",
                                   code="audio_too_long")
    elif len(content) > unknown_duration_max_bytes:
        raise ValidationFailed(f"The recording seems longer than {max_seconds} seconds. Record a shorter clip.",
                               code="audio_too_long")
    return mime, seconds
