"""Secret detector: a rule that stores a credential is worse than no rule."""
from __future__ import annotations

import re

_PATTERNS = [
    r"sk-(ant-)?[A-Za-z0-9_-]{20,}",
    r"(ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{30,}",
    r"github_pat_[A-Za-z0-9_]{30,}",
    r"npm_[A-Za-z0-9]{30,}",
    r"AKIA[0-9A-Z]{16}",
    r"xox[abprs]-[A-Za-z0-9-]{10,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@",
    r"[Bb]earer [A-Za-z0-9._~+/-]{20,}",
    r"(?i:(password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S{6,})",
]
_RE = re.compile("|".join(f"(?:{p})" for p in _PATTERNS))


def looks_secret(text: str) -> bool:
    return bool(_RE.search(text or ""))
