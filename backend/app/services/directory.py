"""Lookup directory for Indian lender Principal Nodal Officers and 4-CIC grievance channels."""

from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

from pydantic import BaseModel

_LENDERS_PATH = Path(__file__).resolve().parents[1] / "data" / "lenders.json"


class LenderContact(BaseModel):
    name: str
    category: str
    nodal_channel: str
    grievance_url: str
    pno_email: str | None = None
    matched: bool = True


class BureauContact(BaseModel):
    name: str
    full_name: str
    portal_url: str
    nodal_email: str
    pno_email: str
    io_channel: str
    matched: bool = True


class ContactPair(BaseModel):
    lender: LenderContact
    bureau: BureauContact


@cache
def _load_directory() -> dict:
    return json.loads(_LENDERS_PATH.read_text(encoding="utf-8"))


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def resolve_contacts(lender_name: str, bureau_name: str) -> ContactPair:
    """Resolve official Lender Nodal Officer and CIC Internal Ombudsman metadata."""
    data = _load_directory()
    l_norm = _norm(lender_name)
    b_norm = _norm(bureau_name)

    lender_contact: LenderContact | None = None
    for entry in data["lenders"]:
        candidates = [_norm(entry["name"]), *(_norm(a) for a in entry.get("aliases", []))]
        if l_norm and any(c == l_norm or c in l_norm or l_norm in c for c in candidates):
            lender_contact = LenderContact(
                name=entry["name"],
                category=entry["category"],
                nodal_channel=entry["nodal_channel"],
                grievance_url=entry["grievance_url"],
                pno_email=entry.get("pno_email"),
                matched=True,
            )
            break

    if lender_contact is None:
        display_lender = lender_name.strip() or "Regulated Lender / NBFC"
        lender_contact = LenderContact(
            name=display_lender,
            category="unknown",
            nodal_channel=(
                f"Principal Nodal Officer, {display_lender} — submit written dispute via the "
                "lender's statutory Grievance Redressal portal or RBI Bank Directory before RB-IOS "
                "escalation."
            ),
            grievance_url="https://www.rbi.org.in/scripts/complaintbank.aspx",
            pno_email=None,
            matched=False,
        )

    bureau_contact: BureauContact | None = None
    for entry in data["bureaus"]:
        candidates = [_norm(entry["name"]), *(_norm(a) for a in entry.get("aliases", []))]
        if b_norm and any(c == b_norm or c in b_norm or b_norm in c for c in candidates):
            bureau_contact = BureauContact(
                name=entry["name"],
                full_name=entry["full_name"],
                portal_url=entry["portal_url"],
                nodal_email=entry["nodal_email"],
                pno_email=entry["pno_email"],
                io_channel=entry["io_channel"],
                matched=True,
            )
            break

    if bureau_contact is None:
        display_bureau = bureau_name.strip() or "Credit Information Company (CIC)"
        bureau_contact = BureauContact(
            name=display_bureau,
            full_name=display_bureau,
            portal_url="https://cms.rbi.org.in",
            nodal_email="Submit via CIC Grievance Portal",
            pno_email="Submit via CIC Principal Nodal Officer",
            io_channel="CIC Internal Ombudsman channel under RBI/CEPD/2025-26/386",
            matched=False,
        )

    return ContactPair(lender=lender_contact, bureau=bureau_contact)
