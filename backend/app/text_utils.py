from __future__ import annotations

import re


_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]")


def normalize_text(raw: str, *, max_chars: int) -> str:
    # Strip NUL/control chars and excessive whitespace; keep newlines for structure.
    s = raw.replace("\r\n", "\n").replace("\r", "\n")
    s = _CONTROL_CHARS_RE.sub("", s)
    s = s.strip()
    if len(s) > max_chars:
        s = s[:max_chars]
    return s

