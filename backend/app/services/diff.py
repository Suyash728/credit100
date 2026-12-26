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
    status: Literal["Mismatch", "Matched", "Not uploaded"]
    detail: str
    account_mask: str | None = None


def _last4(mask: str) -> str:
    digits = re.findall(r"\d", mask)
    return "".join(digits[-4:]) if len(digits) >= 4 else mask.strip().lower()


def _format_inr(amount: int) -> str:
    return f"₹{amount:,}"


def _normalize_status(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _match_noc(tradeline: Tradeline, noc_records: list[NocRecord]) -> NocRecord | None:
    t_last4 = _last4(tradeline.account_mask)
    for noc in noc_records:
        if _last4(noc.account_mask) == t_last4:
            return noc
    t_lender = tradeline.lender.strip().lower()
    for noc in noc_records:
        if noc.lender.strip().lower() == t_lender:
            return noc
    return None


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


def diff_tradelines(tradelines: list[Tradeline], noc_records: list[NocRecord]) -> list[Discrepancy]:
    """Compare each reported bureau tradeline against matching bank NOC closure proof."""
    discrepancies: list[Discrepancy] = []
    for tl in tradelines:
        noc = _match_noc(tl, noc_records)
        if noc is None:
            continue

        tl_status_norm = _normalize_status(tl.status)
        noc_status_norm = _normalize_status(noc.status)
        if tl_status_norm != noc_status_norm and not (
            "closed" in tl_status_norm and "closed" in noc_status_norm
        ):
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


def build_bureau_matrix(
    tradelines: list[Tradeline], noc_records: list[NocRecord]
) -> list[BureauStatus]:
    """Summarize per-bureau compliance status across all 4 Indian credit bureaus."""
    discrepancies = diff_tradelines(tradelines, noc_records)
    by_bureau_tl: dict[str, list[Tradeline]] = {}
    for tl in tradelines:
        canonical = _normalize_bureau(tl.bureau)
        if canonical:
            by_bureau_tl.setdefault(canonical, []).append(tl)

    by_bureau_diff: dict[str, list[Discrepancy]] = {}
    for d in discrepancies:
        canonical = _normalize_bureau(d.bureau)
        if canonical:
            by_bureau_diff.setdefault(canonical, []).append(d)

    matrix: list[BureauStatus] = []
    for bureau in ALL_BUREAUS:
        tls = by_bureau_tl.get(bureau, [])
        diffs = by_bureau_diff.get(bureau, [])
        if not tls:
            matrix.append(
                BureauStatus(
                    bureau=bureau,
                    status="Not uploaded",
                    detail="Not uploaded",
                    account_mask=None,
                )
            )
            continue
        primary = tls[0]
        if diffs:
            matrix.append(
                BureauStatus(
                    bureau=bureau,
                    status="Mismatch",
                    detail=f"{primary.status} {_format_inr(primary.balance_inr)}",
                    account_mask=primary.account_mask,
                )
            )
        else:
            matrix.append(
                BureauStatus(
                    bureau=bureau,
                    status="Matched",
                    detail=f"{primary.status} {_format_inr(primary.balance_inr)}",
                    account_mask=primary.account_mask,
                )
            )
    return matrix
