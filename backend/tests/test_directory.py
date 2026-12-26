"""Unit tests for top-25 lender Nodal Officer and 4-CIC grievance directory lookup."""

from app.services.directory import resolve_contacts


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
