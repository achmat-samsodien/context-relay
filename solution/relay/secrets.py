"""Secret detector: a rule that stores a credential is worse than no rule."""
from __future__ import annotations

import re

_NAME = r"(?:password|passwd|passphrase|pwd|secret|token|api[ _-]?key|access[ _-]?key|private[ _-]?key|credential)"
_PATTERNS = [
    r"sk-(ant-)?[A-Za-z0-9_-]{20,}",
    r"[sr]k_(live|test)_[A-Za-z0-9]{10,}",
    r"(ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{30,}",
    r"github_pat_[A-Za-z0-9_]{30,}",
    r"glpat-[A-Za-z0-9_-]{15,}",
    r"npm_[A-Za-z0-9]{30,}",
    r"(AKIA|ASIA|AIDA|AROA)[0-9A-Z]{16}",
    r"AIza[0-9A-Za-z_-]{30,}",
    r"xox[abprs]-[A-Za-z0-9-]{10,}",
    r"xapp-[A-Za-z0-9-]{10,}",
    r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@",
    r"[Bb]earer\s+[A-Za-z0-9._~+/=-]{16,}",
    r"[Bb]asic\s+[A-Za-z0-9+/]{16,}={0,2}",
    # name=value / "name": "value" / export NAME=value, in any case
    rf"(?i:\w*{_NAME}\w*[\"']?\s*[:=]\s*[\"']?[^\s\"']{{6,}})",
    # prose: "the password is hunter2", "my token is abc123"
    # (a value with a digit or symbol, or any value for a password: "the token is refreshed hourly" is a rule, not a secret)
    rf"(?i:\b{_NAME}\s+(?:is|was|=)\s*[\"']?(?=[^\s\"']*[\d_/+=!@#$%^&*-])[^\s\"']{{6,}})",
    r"(?i:\b(?:password|passwd|passphrase|pwd)\s+(?:is|was)\s*[\"']?[^\s\"']{6,})",
]
_RE = re.compile("|".join(f"(?:{p})" for p in _PATTERNS))
_PEM = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)")


def looks_secret(text: str) -> bool:
    return bool(_RE.search(text or ""))


def scrub(text: str) -> str:
    """text with every secret-looking span replaced; for text that must be kept (failed commands)."""
    return _RE.sub("[removed]", _PEM.sub("[removed]", text or ""))
