"""Sensitive-information scanning and redaction for agent memory files.

Zero-dependency, regex-based detection. Findings carry 1-based line numbers
so a maintainer can jump straight to the offending line before sharing a
handoff file with another agent or committing it to a repository.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Order matters: more specific patterns first so a GitHub token is not
# also reported as a generic secret.
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"
        r"(?:.*?-----END (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----|.*)",
        re.DOTALL,
    )),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("slack_webhook", re.compile(r"(?i)\bhttps?://hooks\.slack\.com/services/[A-Z0-9_-]+/[A-Z0-9_-]+/[A-Z0-9_-]+(?![A-Z0-9_-])")),
    ("discord_webhook", re.compile(r"(?i)\bhttps?://discord(?:app)?\.com/api/webhooks/\d+/[A-Z0-9_-]+(?![A-Z0-9_-])")),
    ("feishu_webhook", re.compile(r"(?i)\bhttps?://(?:open\.feishu\.cn|open\.larksuite\.com)/open-apis/bot/v2/hook/[A-Z0-9_-]+(?![A-Z0-9_-])")),
    ("anthropic_key", re.compile(r"\bsk-ant-(?:api\d{2}-)?[A-Za-z0-9_-]{20,}\b")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{16,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    (
        "secret_assignment",
        re.compile(
            # No \b before the key name: "_" is a word character, so \b
            # would skip prefixed names like DB_PASSWORD or OPENAI_API_KEY.
            r"(?i)(?<![A-Za-z0-9])(?:api[_-]?key|access[_-]?token|auth[_-]?token|secret|password|passwd|pwd)\b"
            r"\s*[:=]\s*['\"]?(?!\[REDACTED:)[^\s'\"]{6,}"
        ),
    ),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    # Nano (XNO): "nano_" or legacy "xrb_", then 60 characters of Nano's
    # base32 alphabet (no 0, 2, l or v); the first one is always 1 or 3.
    (
        "nano_address",
        re.compile(r"(?<![A-Za-z0-9_])(?:nano|xrb)_[13][13-9a-km-uw-z]{59}(?![A-Za-z0-9_])"),
    ),
    (
        "btc_address",
        re.compile(
            r"(?<![A-Za-z0-9])(?:"
            r"[13](?![0-9a-f]{25,34}(?![A-Za-z0-9]))[1-9A-HJ-NP-Za-km-z]{25,34}"
            r"|bc1[ac-hj-np-z02-9]{25,87}"
            r"|BC1[AC-HJ-NP-Z02-9]{25,87}"
            r")(?![A-Za-z0-9])"
        ),
    ),
    ("eth_address", re.compile(r"(?<![A-Za-z0-9])0x[0-9a-fA-F]{40}(?![A-Za-z0-9])")),
    ("cn_mobile", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("ipv4", re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")),
    ("cn_id_card", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
]

REDACTION = "[REDACTED:{kind}]"


@dataclass(frozen=True)
class Finding:
    kind: str
    line: int  # 1-based
    column: int  # 1-based
    match: str

    def masked(self) -> str:
        """A short, safe preview that never shows the full secret."""
        m = self.match
        if len(m) <= 8:
            return m[:2] + "***"
        return m[:4] + "***" + m[-2:]

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "line": self.line,
            "column": self.column,
            "preview": self.masked(),
        }


def scan_text(text: str) -> list[Finding]:
    """Return all findings in *text*, sorted by position.

    Overlapping matches keep the earliest, most specific pattern.
    """
    findings: list[Finding] = []
    taken: list[tuple[int, int]] = []
    for kind, pattern in PATTERNS:
        for m in pattern.finditer(text):
            start, end = m.span()
            if any(start < t_end and end > t_start for t_start, t_end in taken):
                continue
            taken.append((start, end))
            line = text.count("\n", 0, start) + 1
            column = start - text.rfind("\n", 0, start)
            findings.append(Finding(kind, line, column, m.group(0)))
    findings.sort(key=lambda f: (f.line, f.column))
    return findings


def redact_text(text: str) -> tuple[str, list[Finding]]:
    """Return (redacted_text, findings). Original text is untouched."""
    findings = scan_text(text)
    if not findings:
        return text, findings
    out: list[str] = []
    cursor = 0
    # Recompute spans in document order.
    spans: list[tuple[int, int, str]] = []
    taken: list[tuple[int, int]] = []
    for kind, pattern in PATTERNS:
        for m in pattern.finditer(text):
            start, end = m.span()
            if any(start < t_end and end > t_start for t_start, t_end in taken):
                continue
            taken.append((start, end))
            spans.append((start, end, kind))
    for start, end, kind in sorted(spans):
        out.append(text[cursor:start])
        out.append(REDACTION.format(kind=kind))
        cursor = end
    out.append(text[cursor:])
    return "".join(out), findings
