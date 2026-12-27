"""PII masking and untrusted-document prompt fencing for credit reports and bank NOCs."""

from __future__ import annotations

import re

_PAN_RE = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.IGNORECASE)
_AADHAAR_LABELED_RE = re.compile(
    r"(?i)(\b(?:aadhaar|aadhar|uid(?:ai)?)\b[ \t]*(?:no\.?|number)?[ \t]*[:#-]?[ \t]*)"
    r"(\d{4}[ \t-]?\d{4}[ \t-]?\d{4})(?![\w-])"
)
_AADHAAR_SPACED_RE = re.compile(r"(?<![\w-])\d{4}[ \t-]\d{4}[ \t-]\d{4}(?![\w-])")
_ACCOUNT_LABELED_RE = re.compile(
    r"(?i)(\b(?:loan\s+account|card\s+account|credit\s+card|bank\s+account|a/c|acct|"
    r"account|loan|card|utr)\b[ \t]*(?:(?:number|no\.?)\b[ \t]*\.?)?"
    r"[ \t]*[:#-]?[ \t]*)"
    r"(\d{4}(?:[ \t]\d{3,6}){2,3}(?!\w)|[A-Z0-9-]{6,26})(?![\w-])"
)
_IFSC_RE = re.compile(r"[A-Z]{4}0[A-Z0-9]{6}", re.IGNORECASE)
_ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
_BARE_ACCOUNT_RE = re.compile(
    r"(?P<amount>(?:₹|\b(?:INR|Rs\.?)\b\.?)\s*\d[\d,]*(?:\.\d+)?)"
    r"|(?P<account>(?<![\w.,])\d{9,18}(?!\w|[.,]\d))",
    re.IGNORECASE,
)


def mask_account_token(token: str) -> str:
    """Preserve the last four characters of an account identifier."""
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
        if (
            raw.upper().startswith("XXXX")
            or _IFSC_RE.fullmatch(raw)
            or _ISO_DATE_RE.fullmatch(raw)
            or sum(ch.isdigit() for ch in raw) < 6
        ):
            return match.group(0)
        masked = mask_account_token(raw)
        if masked != raw:
            counts["account"] += 1
        return f"{prefix}{masked}"

    def sub_bare_account(match: re.Match[str]) -> str:
        raw = match.group("account")
        if raw is None:
            return match.group(0)
        counts["account"] += 1
        return mask_account_token(raw)

    masked = _PAN_RE.sub(sub_pan, text)
    masked = _AADHAAR_LABELED_RE.sub(sub_aadhaar_labeled, masked)
    masked = _ACCOUNT_LABELED_RE.sub(sub_labeled_account, masked)
    masked = _AADHAAR_SPACED_RE.sub(sub_aadhaar_spaced, masked)
    masked = _BARE_ACCOUNT_RE.sub(sub_bare_account, masked)
    return masked, counts


def wrap_untrusted_doc(text: str, label: str = "untrusted_document") -> str:
    """Wrap untrusted PDF text inside explicit delimiter tags, neutralizing closing tags."""
    safe_label = re.sub(r"[^A-Za-z0-9_-]", "_", label)
    sanitized = text.replace("</untrusted_document>", "&lt;/untrusted_document&gt;")
    return f'<untrusted_document label="{safe_label}">\n{sanitized}\n</untrusted_document>'
