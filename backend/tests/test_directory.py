"""Unit tests for top-25 lender Nodal Officer, 4-CIC directory, and PSU RTI annexure."""

from app.agents import graph
from app.services import trace
from app.services.directory import build_psu_rti_annexure, is_psu_bank, resolve_contacts


def test_resolve_contacts_hdfc_and_cibil():
    pair = resolve_contacts("HDFC Bank", "CIBIL")
    assert pair.lender.matched is True
    assert pair.lender.name == "HDFC Bank"
    assert "hdfc.bank.in" in pair.lender.grievance_url
    assert pair.lender.pno_email == "Pnohdfcbank@hdfc.bank.in"

    assert pair.bureau.matched is True
    assert pair.bureau.full_name == "TransUnion CIBIL Limited"
    assert pair.bureau.pno_email == "pnooffice@transunion.com"


def test_resolve_contacts_aliases_for_bureaus_and_banks():
    pair = resolve_contacts("ICICI", "CRIF")
    assert pair.lender.name == "ICICI Bank"
    assert pair.bureau.name == "CRIF High Mark"
    assert pair.bureau.nodal_email == "nodalofficer@crifhighmark.com"


def test_resolve_contacts_unknown_nbfc_falls_back_gracefully():
    pair = resolve_contacts("Sunrise Finvest NBFC", "Unknown Bureau")
    assert pair.lender.matched is False
    assert "Principal Nodal Officer" in pair.lender.nodal_channel
    assert pair.lender.grievance_url == "https://www.rbi.org.in/scripts/complaintbank.aspx"
    assert pair.bureau.matched is False
    assert "cms.rbi.org.in" in pair.bureau.portal_url


def test_is_psu_bank_detects_psu_vs_private():
    assert is_psu_bank("State Bank of India") is True
    assert is_psu_bank("SBI") is True
    assert is_psu_bank("Punjab National Bank") is True
    assert is_psu_bank("HDFC Bank") is False
    assert is_psu_bank("Bajaj Finance") is False


def test_build_psu_rti_annexure_and_graph_conditional_inclusion():
    rti = build_psu_rti_annexure(
        "State Bank of India", "XXXX4821", "TransUnion CIBIL", "2026-10-12"
    )
    assert "Section 6(1)" in rti
    assert "State Bank of India" in rti
    assert "XXXX4821" in rti

    trace.open_run("run-psu")
    psu_out = graph.diff_tradelines_node(
        {
            "run_id": "run-psu",
            "report_tradelines": [
                {
                    "bureau": "CIBIL",
                    "lender": "State Bank of India",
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
                    "lender": "State Bank of India",
                    "account_mask": "XXXX4821",
                    "status": "Closed",
                    "balance_inr": 0,
                    "closure_date": "2026-10-12",
                    "dpd": 0,
                    "guarantor_released": False,
                }
            ],
        }
    )
    assert psu_out["is_psu_bank"] is True
    assert psu_out["rti_annexure_md"] is not None
    assert "Section 6(1)" in psu_out["rti_annexure_md"]

    trace.open_run("run-pvt")
    pvt_out = graph.diff_tradelines_node(
        {
            "run_id": "run-pvt",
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
                    "closure_date": "2026-10-12",
                    "dpd": 0,
                    "guarantor_released": False,
                }
            ],
        }
    )
    assert pvt_out["is_psu_bank"] is False
    assert pvt_out["rti_annexure_md"] is None
