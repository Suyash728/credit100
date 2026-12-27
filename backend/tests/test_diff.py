"""Unit tests for forensic tradeline-vs-NOC diff and 4-bureau divergence matrix."""

import pytest

from app.services.diff import ALL_BUREAUS, build_bureau_matrix, diff_tradelines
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


@pytest.mark.parametrize("count", [1, 2, 3, 4])
def test_matrix_preserves_coverage_and_identifies_the_actual_mismatched_account(count):
    closed = {
        "lender": "HDFC Bank Ltd",
        "account_mask": "XXXX1111",
        "status": "Closed",
        "balance_inr": 0,
    }
    settled = {**closed, "account_mask": "XXXX2222", "status": "Settled"}
    noc = NocRecord(**{**closed, "lender": "HDFC Bank"})
    other = noc.model_copy(update={"account_mask": "XXXX2222"})
    tradelines = [Tradeline(**closed, bureau=bureau) for bureau in ALL_BUREAUS[:count]]
    tradelines.append(Tradeline(**settled, bureau="CIBIL"))
    matrix = build_bureau_matrix(tradelines, [noc, other])
    assert (matrix[0].status, matrix[0].account_mask) == ("Mismatch", "XXXX2222")
    assert [b.status for b in matrix[1:]] == ["Matched"] * (count - 1) + ["Not uploaded"] * (
        4 - count
    )
    assert [d.field for d in diff_tradelines(tradelines, [noc, other])] == ["Account Status"]


def test_unrelated_or_ambiguous_noc_never_verifies_a_tradeline():
    values = {
        "lender": "HDFC Bank",
        "account_mask": "XXXX1111",
        "status": "Closed",
        "balance_inr": 0,
    }
    row = Tradeline(**values, bureau="CIBIL")
    noc = NocRecord(**values)
    wrong_account = noc.model_copy(update={"account_mask": "XXXX2222"})
    wrong_lender = noc.model_copy(update={"lender": "Axis Bank"})
    for nocs in ([wrong_account], [wrong_lender], [noc, noc]):
        assert diff_tradelines([row], nocs) == []
        assert build_bureau_matrix([row], nocs)[0].status == "No matching NOC"
    unknown_account = row.model_copy(update={"account_mask": "Unknown"})
    unknown_noc = noc.model_copy(update={"account_mask": "Unknown"})
    assert build_bureau_matrix([unknown_account], [unknown_noc])[0].status == "No matching NOC"
