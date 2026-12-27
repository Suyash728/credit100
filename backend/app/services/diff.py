"""Forensic diff engine comparing credit-report tradelines against bank NOC records."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel

from app.services.extract import NocRecord, Tradeline

ALL_BUREAUS: tuple[Literal["CIBIL", "Experian", "CRIF High Mark", "Equifax"], ...] = (
    "CIBIL",
    "Experian",
    "CRIF High Mark",
    "Equifax",
)


class Discrepancy(BaseModel):
    field: str
    bureau: str
    account_mask: str
    report_value: str
    noc_value: str
    severity: Literal["high", "medium", "low"]
    summary: str


class BureauStatus(BaseModel):
    bureau: Literal["CIBIL", "Experian", "CRIF High Mark", "Equifax"]
    status: Literal["Mismatch", "Matched", "No matching NOC", "Not uploaded"]
    detail: str
    account_mask: str | None = None


def _last4(mask: str) -> str | None:
    digits = re.findall(r"\d", mask)
    return "".join(digits[-4:]) if len(digits) >= 4 else None


def _format_inr(amount: int) -> str:
    return f"₹{amount:,}"


def _normalize_status(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _lender_key(name: str) -> str:
    return re.sub(r" (?:limited|ltd)$", "", _normalize_status(name))


def _match_noc(tradeline: Tradeline, noc_records: list[NocRecord]) -> NocRecord | None:
    account = _last4(tradeline.account_mask)
    if account is None:
        return None
    lender = _lender_key(tradeline.lender)
    matches = [
        noc
        for noc in noc_records
        if _last4(noc.account_mask) == account and _lender_key(noc.lender) == lender
    ]
    return matches[0] if len(matches) == 1 else None


def _status_key(value: str) -> str:
    status = _normalize_status(value)
    if status in {"account closed", "closed account", "closed paid in full", "paid in full closed"}:
        return "closed"
    return status


BureauName = Literal["CIBIL", "Experian", "CRIF High Mark", "Equifax"]


def _normalize_bureau(name: str) -> BureauName | None:
    low = name.strip().lower()
    if "cibil" in low:
        return "CIBIL"
    if "experian" in low:
        return "Experian"
    if "crif" in low:
        return "CRIF High Mark"
    if "equifax" in low:
        return "Equifax"
    return None


def _compare(tl: Tradeline, noc: NocRecord) -> list[Discrepancy]:
    discrepancies: list[Discrepancy] = []
    if _status_key(tl.status) != _status_key(noc.status):
        discrepancies.append(
            Discrepancy(
                field="Account Status",
                bureau=tl.bureau,
                account_mask=tl.account_mask,
                report_value=tl.status,
                noc_value=noc.status,
                severity="high",
                summary=f"{tl.bureau} reports '{tl.status}' despite NOC '{noc.status}'.",
            )
        )

    if tl.balance_inr != noc.balance_inr:
        discrepancies.append(
            Discrepancy(
                field="Current Balance",
                bureau=tl.bureau,
                account_mask=tl.account_mask,
                report_value=_format_inr(tl.balance_inr),
                noc_value=_format_inr(noc.balance_inr),
                severity="high",
                summary=(
                    f"{tl.bureau} reports balance {_format_inr(tl.balance_inr)} "
                    f"vs NOC {_format_inr(noc.balance_inr)}."
                ),
            )
        )

    if tl.dpd != noc.dpd:
        discrepancies.append(
            Discrepancy(
                field="DPD History",
                bureau=tl.bureau,
                account_mask=tl.account_mask,
                report_value=f"{tl.dpd}+ DPD" if tl.dpd > 0 else "0 DPD",
                noc_value=f"{noc.dpd} DPD",
                severity="high" if tl.dpd >= 60 else "medium",
                summary=f"{tl.bureau} reports {tl.dpd} DPD while NOC shows {noc.dpd} DPD.",
            )
        )

    if tl.guarantor and noc.guarantor_released:
        discrepancies.append(
            Discrepancy(
                field="Guarantor Liability",
                bureau=tl.bureau,
                account_mask=tl.account_mask,
                report_value="Active Guarantor",
                noc_value="Released per Lender Letter",
                severity="high",
                summary=f"{tl.bureau} still lists borrower as active guarantor after release.",
            )
        )

    return discrepancies


def audit_tradelines(
    tradelines: list[Tradeline], noc_records: list[NocRecord]
) -> tuple[list[Discrepancy], list[BureauStatus]]:
    """Compare each evidence pair once and summarize the most relevant row per bureau."""
    discrepancies: list[Discrepancy] = []
    by_bureau: dict[BureauName, tuple[int, BureauStatus]] = {}
    for tl in tradelines:
        noc = _match_noc(tl, noc_records)
        findings = _compare(tl, noc) if noc else []
        discrepancies.extend(findings)
        bureau = _normalize_bureau(tl.bureau)
        if bureau is None:
            continue
        rank = 2 if findings else 1 if noc is None else 0
        previous = by_bureau.get(bureau)
        if previous is None or rank > previous[0]:
            status = ("Matched", "No matching NOC", "Mismatch")[rank]
            by_bureau[bureau] = (
                rank,
                BureauStatus(
                    bureau=bureau,
                    status=status,
                    detail=f"{tl.status} {_format_inr(tl.balance_inr)}",
                    account_mask=tl.account_mask,
                ),
            )

    return discrepancies, [
        by_bureau[bureau][1]
        if bureau in by_bureau
        else BureauStatus(bureau=bureau, status="Not uploaded", detail="Not uploaded")
        for bureau in ALL_BUREAUS
    ]


def diff_tradelines(tradelines: list[Tradeline], noc_records: list[NocRecord]) -> list[Discrepancy]:
    return audit_tradelines(tradelines, noc_records)[0]


def build_bureau_matrix(
    tradelines: list[Tradeline], noc_records: list[NocRecord]
) -> list[BureauStatus]:
    return audit_tradelines(tradelines, noc_records)[1]
