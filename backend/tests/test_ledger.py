"""Unit tests for deterministic ₹100/day statutory ledger and RB-IOS 2026 caps."""

from datetime import date, timedelta

import pytest

from app.services.ledger import compute_statutory_ledger


def test_ledger_day47_computes_17_overdue_days_and_1700_inr():
    ref = date(2026, 12, 26)
    dispute = ref - timedelta(days=47)
    ledger = compute_statutory_ledger(
        dispute_date=dispute,
        ref_date=ref,
        io_reviewed=True,
        consequential_loss_inr=125000,
    )
    assert ledger.days_elapsed == 47
    assert ledger.overdue_days == 17
    assert ledger.penalty_inr == 1700
    assert ledger.admissible_for_rbios is True
    assert ledger.stage == "stage_2_overdue"
    assert ledger.total_claim_inr == 126700


def test_ledger_boundary_day30_and_day31():
    ref = date(2026, 12, 26)
    day30 = compute_statutory_ledger(ref - timedelta(days=30), ref, io_reviewed=False)
    assert day30.overdue_days == 0
    assert day30.penalty_inr == 0
    assert day30.admissible_for_rbios is True

    day31 = compute_statutory_ledger(ref - timedelta(days=31), ref, io_reviewed=False)
    assert day31.overdue_days == 1
    assert day31.penalty_inr == 100


def test_ledger_day12_and_missing_dispute_date_route_to_stage1():
    ref = date(2026, 12, 26)
    day12 = compute_statutory_ledger(ref - timedelta(days=12), ref, io_reviewed=False)
    assert day12.days_elapsed == 12
    assert day12.penalty_inr == 0
    assert day12.admissible_for_rbios is False
    assert day12.stage == "stage_1_day0"

    missing = compute_statutory_ledger(None, ref, io_reviewed=False)
    assert missing.admissible_for_rbios is False
    assert missing.stage == "stage_1_day0"


def test_ledger_rejects_future_date_and_over_cap_loss():
    ref = date(2026, 12, 26)
    with pytest.raises(ValueError, match="future"):
        compute_statutory_ledger(ref + timedelta(days=1), ref, io_reviewed=True)

    with pytest.raises(ValueError, match="3,000,000"):
        compute_statutory_ledger(
            ref - timedelta(days=47),
            ref,
            io_reviewed=True,
            consequential_loss_inr=3_500_000,
        )
