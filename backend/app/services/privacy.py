"""PII masking and untrusted-document prompt fencing for credit reports and bank NOCs."""

from __future__ import annotations

import re

_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
_AADHAAR_LABELED_RE = re.compile(
    r"(?i)(\b(?:aadhaar|aadhar|uid)\s*(?:no\.?|number|#)?\s*[:#-]?\s*)(\d{4}[\s-]?\d{4}[\s-]?\d{4})\b"
)
_AADHAAR_SPACED_RE = re.compile(r"(?<!\d)\d{4}[\s-]\d{4}[\s-]\d{4}(?!\d)")
_ACCOUNT_LABELED_RE = re.compile(
    r"(?i)(\b(?:loan\s+account|credit\s+card|bank\s+account|a/c|acct|account|loan|card|utr)"
    r"\s*(?:no\.?|number|#)?\s*[:#-]?\s*)([A-Z0-9-]{6,22})"
)
_BARE_ACCOUNT_RE = re.compile(r"(?<!\d)(\d{9,18})(?!\d)")


def _mask_account_token(token: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", token)
    if len(cleaned) <= 4:
        return token
    return f"XXXX{cleaned[-4:]}"


def mask_pii(text: str) -> tuple[str, dict[str, int]]:
    """Redact PAN, Aadhaar, and full account numbers (preserving last 4 digits)."""
    counts = {"pan": 0, "aadhaar": 0, "account": 0}

    def sub_pan(_match: re.Match[str]) -> str:
        counts["pan"] += 1
        return "[PAN_REDACTED]"

    def sub_aadhaar_labeled(match: re.Match[str]) -> str:
        counts["aadhaar"] += 1
        return f"{match.group(1)}[AADHAAR_REDACTED]"

    def sub_aadhaar_spaced(_match: re.Match[str]) -> str:
        counts["aadhaar"] += 1
        return "[AADHAAR_REDACTED]"

    def sub_labeled_account(match: re.Match[str]) -> str:
        prefix, raw = match.group(1), match.group(2)
        if not any(ch.isdigit() for ch in raw):
            return match.group(0)
        masked = _mask_account_token(raw)
        if masked != raw:
            counts["account"] += 1
        return f"{prefix}{masked}"

    def sub_bare_account(match: re.Match[str]) -> str:
        raw = match.group(1)
        counts["account"] += 1
        return _mask_account_token(raw)

    masked = _PAN_RE.sub(sub_pan, text)
    masked = _AADHAAR_LABELED_RE.sub(sub_aadhaar_labeled, masked)
    masked = _AADHAAR_SPACED_RE.sub(sub_aadhaar_spaced, masked)
    masked = _ACCOUNT_LABELED_RE.sub(sub_labeled_account, masked)
    masked = _BARE_ACCOUNT_RE.sub(sub_bare_account, masked)
    return masked, counts


def wrap_untrusted_doc(text: str, label: str = "untrusted_document") -> str:
    """Wrap untrusted PDF text inside explicit delimiter tags, neutralizing closing tags."""
    safe_label = re.sub(r"[^A-Za-z0-9_-]", "_", label)
    sanitized = text.replace("</untrusted_document>", "&lt;/untrusted_document&gt;")
    return f'<untrusted_document label="{safe_label}">\n{sanitized}\n</untrusted_document>'
