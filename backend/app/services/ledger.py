"""Deterministic statutory RBI ₹100/day penalty ledger and admissibility gate (zero LLM math)."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel

STATUTORY_WINDOW_DAYS = 30
DAILY_COMPENSATION_INR = 100
RBIOS_CONSEQUENTIAL_CAP_INR = 3_000_000
RBIOS_HARASSMENT_CAP_INR = 300_000


class StatutoryLedger(BaseModel):
    dispute_date: date | None
    ref_date: date
    days_remaining: int
    days_elapsed: int
    overdue_days: int
    penalty_inr: int
    admissible_for_rbios: bool
    stage: Literal["stage_1_day0", "stage_2_overdue"]
    admissibility_reason: str
    io_reviewed: bool
    io_gate_status: str
    consequential_loss_inr: int
    total_claim_inr: int


def compute_statutory_ledger(
    dispute_date: date | None,
    ref_date: date,
    io_reviewed: bool,
    consequential_loss_inr: int = 0,
) -> StatutoryLedger:
    """Compute statutory delay days, ₹100/day compensation, and RB-IOS 2026 admissibility."""
    if consequential_loss_inr < 0:
        raise ValueError("Consequential loss cannot be negative.")
    if consequential_loss_inr > RBIOS_CONSEQUENTIAL_CAP_INR:
        raise ValueError(
            f"Consequential loss ₹{consequential_loss_inr:,} exceeds RB-IOS 2026 cap "
            f"of ₹{RBIOS_CONSEQUENTIAL_CAP_INR:,}."
        )

    if dispute_date is None:
        return StatutoryLedger(
            dispute_date=None,
            ref_date=ref_date,
            days_remaining=STATUTORY_WINDOW_DAYS,
            days_elapsed=0,
            overdue_days=0,
            penalty_inr=0,
            admissible_for_rbios=False,
            stage="stage_1_day0",
            admissibility_reason=(
                "No prior Day-0 dispute proof date supplied; routing to Day-0 parallel "
                "Lender Nodal Officer + CIC notice to start the 30-day clock."
            ),
            io_reviewed=io_reviewed,
            io_gate_status="Pending Day-0 filing",
            consequential_loss_inr=0,
            total_claim_inr=0,
        )

    if dispute_date > ref_date:
        raise ValueError("Dispute date cannot be in the future relative to the audit date.")

    days_elapsed = (ref_date - dispute_date).days
    overdue_days = max(0, days_elapsed - STATUTORY_WINDOW_DAYS)
    penalty_inr = overdue_days * DAILY_COMPENSATION_INR

    if days_elapsed < STATUTORY_WINDOW_DAYS:
        remaining = STATUTORY_WINDOW_DAYS - days_elapsed
        return StatutoryLedger(
            dispute_date=dispute_date,
            ref_date=ref_date,
            days_remaining=remaining,
            days_elapsed=days_elapsed,
            overdue_days=0,
            penalty_inr=0,
            admissible_for_rbios=False,
            stage="stage_1_day0",
            admissibility_reason=(
                f"Only {days_elapsed} calendar days elapsed (< 30-day statutory window; "
                f"{remaining} days remaining). Premature RB-IOS filing blocked; issuing "
                "initial rectification reminder."
            ),
            io_reviewed=io_reviewed,
            io_gate_status="Awaiting 30-day statutory window",
            consequential_loss_inr=0,
            total_claim_inr=0,
        )

    io_gate_status = (
        "CIC Internal Ombudsman reviewed/rejected (RBI/CEPD/2025-26/386 satisfied)"
        if io_reviewed
        else "CIC Internal Ombudsman review missing — flag under RBI/CEPD/2025-26/386"
    )

    return StatutoryLedger(
        dispute_date=dispute_date,
        ref_date=ref_date,
        days_remaining=0,
        days_elapsed=days_elapsed,
        overdue_days=overdue_days,
        penalty_inr=penalty_inr,
        admissible_for_rbios=True,
        stage="stage_2_overdue",
        admissibility_reason=(
            f"{days_elapsed} calendar days elapsed ({overdue_days} overdue past Day 30). "
            f"Statutory compensation accrued: ₹{penalty_inr:,} (@ ₹100/day)."
        ),
        io_reviewed=io_reviewed,
        io_gate_status=io_gate_status,
        consequential_loss_inr=consequential_loss_inr,
        total_claim_inr=penalty_inr + consequential_loss_inr,
    )
