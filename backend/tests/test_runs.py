"""Agent runs: validation, Day-0 vs overdue flows, PDF upload, interrupt/resume, export."""

import time
from datetime import date, timedelta

import pytest

from app.services import llm
from tests.test_extract import _make_minimal_pdf

ENVELOPE_KEYS = {"success", "data", "error"}


@pytest.mark.parametrize(
    "payload",
    [{}, {"sample_id": ""}, {"report_text": "only report"}],
    ids=["empty-object", "empty-sample-id", "missing-noc"],
)
def test_invalid_body_returns_422_envelope(client, payload):
    r = client.post("/api/runs", json=payload)
    assert r.status_code == 422
    body = r.json()
    assert set(body) == ENVELOPE_KEYS
    assert body["success"] is False and body["data"] is None
    assert body["error"].startswith("invalid request")


def test_future_dispute_date_returns_422_envelope(client):
    future = (date.today() + timedelta(days=5)).isoformat()
    r = client.post(
        "/api/runs",
        json={"sample_id": "day47_auto_loan", "dispute_date": future},
    )
    assert r.status_code == 422
    assert r.json()["success"] is False
    assert "future" in r.json()["error"]


def test_unknown_sample_and_run_return_404_envelope(client):
    r_sample = client.post("/api/runs", json={"sample_id": "unknown_case"})
    assert r_sample.status_code == 404
    assert r_sample.json()["success"] is False

    r_get = client.get("/api/runs/doesnotexist")
    assert r_get.status_code == 404
    assert r_get.json()["success"] is False

    r_resume = client.post("/api/runs/doesnotexist/resume", json={"approve": True})
    assert r_resume.status_code == 404
    assert r_resume.json()["success"] is False


def test_rate_limit_returns_429_envelope(client, monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    monkeypatch.setenv("RATE_LIMIT", "2/minute")
    for _ in range(2):
        assert (
            client.post("/api/runs", json={"sample_id": "day12_guarantor_error"}).status_code == 200
        )
    r = client.post("/api/runs", json={"sample_id": "day12_guarantor_error"})
    assert r.status_code == 429
    assert r.json()["success"] is False and "rate limit" in r.json()["error"]


def _wait(client, run_id, done):
    data = {}
    for _ in range(120):
        data = client.get(f"/api/runs/{run_id}").json()["data"]
        if done(data):
            return data
        time.sleep(0.05)
    raise AssertionError(f"run {run_id} did not finish: {data}")


def test_day47_interrupt_resume_and_export_md_and_json(client, monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    run_id = client.post("/api/runs", json={"sample_id": "day47_auto_loan"}).json()["data"][
        "run_id"
    ]
    data = _wait(client, run_id, lambda d: any(e["status"] == "interrupted" for e in d["events"]))
    assert data["state"]["penalty_inr"] == 1700
    assert data["state"]["overdue_days"] == 17

    res_resume = client.post(
        f"/api/runs/{run_id}/resume",
        json={
            "approve": True,
            "consequential_loss_inr": 125000,
            "loss_note": "Home loan delayed",
        },
    )
    assert res_resume.status_code == 200
    assert res_resume.json()["success"] is True

    final = _wait(client, run_id, lambda d: d["state"].get("result"))
    assert final["state"]["result"] == "rbios_dossier_ready"
    assert final["state"]["total_claim_inr"] == 126700

    md_resp = client.get(f"/api/runs/{run_id}/export?format=md")
    assert md_resp.status_code == 200
    assert "₹1,700" in md_resp.text
    assert "RBI PR1042" in md_resp.text
    assert "RBI MD 13276" in md_resp.text

    json_resp = client.get(f"/api/runs/{run_id}/export?format=json")
    assert json_resp.status_code == 200
    assert json_resp.json()["data"]["total_claim_inr"] == 126700


def test_day12_routes_to_stage1_without_interrupt(client, monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    run_id = client.post("/api/runs", json={"sample_id": "day12_guarantor_error"}).json()["data"][
        "run_id"
    ]
    final = _wait(client, run_id, lambda d: d["state"].get("result"))
    assert final["state"]["stage"] == "stage_1_day0"
    assert final["state"]["result"] == "stage_1_notice_ready"


def test_multipart_pdf_upload_runs_end_to_end(client, monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    report_pdf = _make_minimal_pdf("CIBIL Report HDFC Auto Loan XXXX4821 Written-Off 42800")
    noc_pdf = _make_minimal_pdf("HDFC Bank NOC XXXX4821 Closed 0")
    dispute_date = (date.today() - timedelta(days=40)).isoformat()
    r = client.post(
        "/api/runs",
        data={"dispute_date": dispute_date, "io_reviewed": "true"},
        files={
            "report_pdf": ("report.pdf", report_pdf, "application/pdf"),
            "noc_pdf": ("noc.pdf", noc_pdf, "application/pdf"),
        },
    )
    assert r.status_code == 200
    run_id = r.json()["data"]["run_id"]
    data = _wait(client, run_id, lambda d: any(e["status"] == "interrupted" for e in d["events"]))
    assert data["state"]["penalty_inr"] == 1000


def test_graph_error_surfaces_in_trace(client, monkeypatch):
    def boom(*_a, **_k):
        raise llm.AllTiersFailed("groq: no GROQ_API_KEY")

    monkeypatch.setattr(llm, "chat", boom)
    run_id = client.post("/api/runs", json={"sample_id": "day12_guarantor_error"}).json()["data"][
        "run_id"
    ]
    data = _wait(client, run_id, lambda d: any(e["status"] == "error" for e in d["events"]))
    err = next(e for e in data["events"] if e["status"] == "error")
    assert err["node"] == "graph" and "no GROQ_API_KEY" in err["error"]
