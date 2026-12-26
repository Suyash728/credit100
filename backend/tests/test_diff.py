"""Unit tests for forensic tradeline-vs-NOC diff and 4-bureau divergence matrix."""

from app.services.diff import build_bureau_matrix, diff_tradelines
from app.services.extract import NocRecord, Tradeline


def test_diff_tradelines_flags_day47_written_off_vs_closed_noc():
    tradelines = [
        Tradeline(
            bureau="CIBIL",
            lender="HDFC Bank",
            account_mask="XXXX4821",
            status="Written-Off",
            balance_inr=42800,
            dpd=120,
        ),
        Tradeline(
            bureau="Experian",
            lender="HDFC Bank",
            account_mask="XXXX4821",
            status="Closed",
            balance_inr=0,
            dpd=0,
        ),
    ]
    nocs = [
        NocRecord(
            lender="HDFC Bank",
            account_mask="XXXX4821",
            status="Closed",
            balance_inr=0,
            dpd=0,
        )
    ]
    diffs = diff_tradelines(tradelines, nocs)
    fields = {d.field: d for d in diffs}
    assert fields["Account Status"].report_value == "Written-Off"
    assert fields["Account Status"].noc_value == "Closed"
    assert fields["Current Balance"].report_value == "₹42,800"
    assert fields["Current Balance"].noc_value == "₹0"
    assert fields["DPD History"].report_value == "120+ DPD"

    matrix = {b.bureau: b for b in build_bureau_matrix(tradelines, nocs)}
    assert matrix["CIBIL"].status == "Mismatch"
    assert matrix["Experian"].status == "Matched"
    assert matrix["CRIF High Mark"].status == "Not uploaded"
    assert matrix["Equifax"].status == "Not uploaded"


def test_diff_tradelines_clean_match_returns_zero_discrepancies():
    tradelines = [
        Tradeline(
            bureau="CIBIL",
            lender="HDFC Bank",
            account_mask="XXXX4821",
            status="Closed",
            balance_inr=0,
            dpd=0,
        )
    ]
    nocs = [
        NocRecord(
            lender="HDFC Bank",
            account_mask="XXXX4821",
            status="Closed",
            balance_inr=0,
            dpd=0,
        )
    ]
    assert diff_tradelines(tradelines, nocs) == []


def test_diff_tradelines_flags_guarantor_attribution():
    tradelines = [
        Tradeline(
            bureau="Experian",
            lender="Axis Bank",
            account_mask="XXXX9104",
            status="Active - Guarantor Default",
            balance_inr=315000,
            dpd=60,
            guarantor=True,
        )
    ]
    nocs = [
        NocRecord(
            lender="Axis Bank",
            account_mask="XXXX9104",
            status="Guarantor Released",
            balance_inr=0,
            dpd=0,
            guarantor_released=True,
        )
    ]
    diffs = diff_tradelines(tradelines, nocs)
    assert any(d.field == "Guarantor Liability" for d in diffs)
