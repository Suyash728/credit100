"""Unit tests for PDF extraction and schema-validated document parsing."""

import json
from dataclasses import replace

import pytest

from app.services import llm
from app.services.extract import PdfExtractionError, extract_pdf_text, parse_case_documents
from tests.conftest import timeout_error


def _make_minimal_pdf(text: str) -> bytes:
    """Build a valid single-page PDF containing `text` without external test fixtures."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        (
            b"4 0 obj << /Length "
            + str(len(stream)).encode()
            + b" >> stream\n"
            + stream
            + b"\nendstream endobj\n"
        ),
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode())
    out.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode()
    )
    return bytes(out)


def test_extract_pdf_text_reads_valid_pdf():
    pdf_bytes = _make_minimal_pdf("CIBIL Report HDFC Auto Loan XXXX4821 Written-Off 42800")
    text = extract_pdf_text(pdf_bytes)
    assert "HDFC Auto Loan XXXX4821" in text


@pytest.mark.parametrize(
    "payload",
    [b"", b"not a pdf at all", b"%PDF-1.4\ncorrupt-body"],
    ids=["empty", "non-pdf", "corrupt"],
)
def test_extract_pdf_text_rejects_invalid_bytes(payload):
    with pytest.raises(PdfExtractionError):
        extract_pdf_text(payload)


def test_extract_pdf_text_rejects_oversized_pdf():
    oversized = b"%PDF-1.4\n" + (b"0" * (10 * 1024 * 1024 + 10))
    with pytest.raises(PdfExtractionError, match="exceeds maximum size"):
        extract_pdf_text(oversized, max_mb=10)


def test_parse_case_documents_mock_mode(monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    parsed = parse_case_documents(
        "PAN ABCDE1234F CIBIL HDFC Auto Loan 451299004821 Written-Off ₹42,800",
        "HDFC NOC Closed ₹0",
    )
    assert parsed.tier_used == "mock"
    assert parsed.pii_redactions["pan"] == 1
    assert parsed.pii_redactions["account"] == 1
    assert parsed.report_tradelines[0].status == "Written-Off"
    assert parsed.noc_records[0].balance_inr == 0


def test_parse_case_documents_falls_back_on_tier_timeout_and_retries_schema(llm_mock):
    valid_payload = json.dumps(
        {
            "report_tradelines": [
                {
                    "bureau": "CIBIL",
                    "lender": "HDFC Bank",
                    "account_mask": "XXXX4821",
                    "account_type": "Auto Loan",
                    "status": "Written-Off",
                    "balance_inr": 42800,
                    "dpd": 120,
                    "guarantor": False,
                }
            ],
            "noc_records": [
                {
                    "lender": "HDFC Bank",
                    "account_mask": "XXXX4821",
                    "status": "Closed",
                    "balance_inr": 0,
                    "dpd": 0,
                    "guarantor_released": False,
                }
            ],
        }
    )
    llm_mock.behaviour["groq"] = timeout_error()
    llm_mock.behaviour["gemini"] = valid_payload
    parsed = parse_case_documents("CIBIL Written-Off 42800", "NOC Closed 0")
    assert parsed.tier_used == "gemini"
    assert llm_mock.calls == ["groq", "gemini"]


def test_parse_case_documents_privacy_mode_uses_local_only(llm_mock, monkeypatch):
    monkeypatch.setenv("PRIVACY_MODE", "1")
    row = {
        "lender": "HDFC Bank",
        "account_mask": "XXXX4821",
        "status": "Closed",
        "balance_inr": 0,
    }
    llm_mock.behaviour["local"] = json.dumps(
        {"report_tradelines": [{**row, "bureau": "CIBIL"}], "noc_records": [row]}
    )
    parsed = parse_case_documents("Report text", "NOC text")
    assert parsed.tier_used == "local"
    assert llm_mock.calls == ["local"]


def test_extraction_retries_when_a_reported_bureau_is_missing(monkeypatch):
    row = {"lender": "HDFC Bank", "account_mask": "XXXX4821", "status": "Closed", "balance_inr": 0}
    payload = {"report_tradelines": [{**row, "bureau": "CIBIL / Experian"}], "noc_records": [row]}
    first = llm.LLMResult(json.dumps(payload), "local", "test", 1)
    payload["report_tradelines"] = [{**row, "bureau": "CIBIL"}, {**row, "bureau": "Experian"}]
    replies = iter((first, replace(first, text=json.dumps(payload))))

    def complete(messages, **kwargs):
        content = messages[-1]["content"]
        assert "451299004821" not in content
        assert "XXXX4821" in content and "₹42,800" in content
        assert kwargs["tiers"] == ("local",)
        return next(replies)

    monkeypatch.setattr(llm, "chat", complete)
    out = parse_case_documents(
        "Bureau: CIBIL | Balance: ₹42,800 | Account: 451299004821\nBureau: Experian",
        "Account: 451299004821",
        privacy_mode=True,
    )
    assert [row.bureau for row in out.report_tradelines] == ["CIBIL", "Experian"]
