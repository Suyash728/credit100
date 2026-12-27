"""Unit and integration tests for the 2-stage RBI enforcement LangGraph."""

import json

from app.agents import graph
from app.seed import get_samples
from app.services import llm, trace


def _by_id(sample_id: str) -> dict:
    return next(s for s in get_samples() if s["id"] == sample_id)


def test_graph_day47_interrupts_and_resumes_to_rbios_pack(monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    sample = _by_id("day47_auto_loan")
    run_id = "run-day47"
    trace.open_run(run_id)

    out = graph.start(
        run_id,
        case_id=sample["id"],
        raw_report_text=sample["report_text"],
        raw_noc_text=sample["noc_text"],
        dispute_opened_date=sample["dispute_opened_date"],
        ref_date=sample["ref_date"],
        io_reviewed=sample["io_reviewed"],
    )
    assert "__interrupt__" in out
    assert out["stage"] == "stage_2_overdue"
    assert out["days_elapsed"] == 47
    assert out["overdue_days"] == 17
    assert out["penalty_inr"] == 1700
    assert out["admissible_for_rbios"] is True
    assert any(d["field"] == "Account Status" for d in out["discrepancies"])

    final = graph.resume(
        run_id,
        approve=True,
        consequential_loss_inr=125000,
        loss_note="Home loan rejected due to Written-Off entry.",
    )
    assert "__interrupt__" not in final
    assert final["result"] == "rbios_dossier_ready"
    assert final["total_claim_inr"] == 126700
    assert "₹1,700" in final["dossier_md"]
    press_releases = [item for item in final["citations"] if item.get("order_date")]
    assert len(press_releases) == 3
    assert {item["order_date"] for item in press_releases} == {"2026-08-31"}
    assert {item["published_date"] for item in press_releases} == {"2026-09-04"}
    assert "RBI PR1042" in final["dossier_md"]
    assert "RBI MD 13276" in final["dossier_md"]


def test_graph_day12_routes_to_stage1_without_interrupt(monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    sample = _by_id("day12_guarantor_error")
    run_id = "run-day12"
    trace.open_run(run_id)

    out = graph.start(
        run_id,
        case_id=sample["id"],
        raw_report_text=sample["report_text"],
        raw_noc_text=sample["noc_text"],
        dispute_opened_date=sample["dispute_opened_date"],
        ref_date=sample["ref_date"],
        io_reviewed=sample["io_reviewed"],
    )
    assert "__interrupt__" not in out
    assert out["stage"] == "stage_1_day0"
    assert out["admissible_for_rbios"] is False
    assert out["penalty_inr"] == 0
    assert out["result"] == "stage_1_notice_ready"
    assert "Initial Parallel Notice" in out["dossier_md"]


def test_graph_reject_cancels_rbios_pack(monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    sample = _by_id("day68_settled_card")
    run_id = "run-day68-cancel"
    trace.open_run(run_id)

    out = graph.start(
        run_id,
        case_id=sample["id"],
        raw_report_text=sample["report_text"],
        raw_noc_text=sample["noc_text"],
        dispute_opened_date=sample["dispute_opened_date"],
        ref_date=sample["ref_date"],
        io_reviewed=sample["io_reviewed"],
    )
    assert "__interrupt__" in out
    assert out["penalty_inr"] == 3800

    final = graph.resume(run_id, approve=False)
    assert final["result"] == "action cancelled"
    assert "Escalation Cancelled" in final["dossier_md"]


def test_graph_dossier_llm_retries_invalid_schema_and_falls_back(monkeypatch):
    monkeypatch.delenv("LLM_MOCK", raising=False)
    calls: list[tuple[tuple[str, ...] | None, str | None]] = []
    valid_dossier = json.dumps(
        {"evidence_summary": "CIBIL reports a default on a closed auto loan."}
    )

    def fake_chat(_messages, **kwargs):
        calls.append((kwargs.get("tiers"), kwargs.get("model")))
        if len(calls) == 1:
            return llm.LLMResult("not valid json", "gemini", "gemini-3.8-flash", 10)
        return llm.LLMResult(valid_dossier, "gemini", "gemini-3.8-flash", 12)

    monkeypatch.setattr(llm, "chat", fake_chat)
    state: graph.CaseState = {
        "run_id": "run-retry",
        "case_id": "day47_auto_loan",
        "days_elapsed": 47,
        "overdue_days": 17,
        "penalty_inr": 1700,
        "consequential_loss_inr": 10000,
        "loss_note": "Delay cost",
        "total_claim_inr": 11700,
        "io_gate_status": "Reviewed",
        "approved": True,
        "discrepancies": [],
    }
    trace.open_run("run-retry")
    out = graph.synthesize_rbios_pack(state)
    assert out["result"] == "rbios_dossier_ready"
    assert "CIBIL reports a default on a closed auto loan." in out["dossier_md"]
    assert len(calls) == 2


def test_dossier_uses_deterministic_compensation_when_model_reverses_payer(monkeypatch):
    misleading = json.dumps({"evidence_summary": "Remove the borrower penalty of ₹3,800."})
    monkeypatch.setattr(
        llm, "chat", lambda *_args, **_kwargs: llm.LLMResult(misleading, "local", "test", 1)
    )
    out = graph.synthesize_rbios_pack(
        {
            "run_id": "bad-narrative",
            "approved": True,
            "privacy_mode": True,
            "penalty_inr": 3800,
            "total_claim_inr": 3800,
        }
    )
    assert "borrower penalty" not in out["dossier_md"]
    assert "₹3,800" in out["dossier_md"]
    assert (
        "payable by the responsible lender and/or credit bureau to the borrower"
        in out["dossier_md"]
    )
