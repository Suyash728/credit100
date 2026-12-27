"""Agent runs: validation, Day-0 vs overdue flows, PDF upload, interrupt/resume, export."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Event

import pytest

from app.agents import graph
from app.routes import runs
from app.services import extract, llm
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
    assert err["node"] == "graph" and err["error"] == "Model service unavailable. Retry the audit."


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (b"", "empty"),
        (b"an image", "expected a valid PDF"),
        (b"%PDF-1.7\ncorrupt", "Corrupt or unreadable PDF"),
        (b"%PDF-" + b"0" * extract.MAX_PDF_BYTES, "exceeds maximum size"),
    ],
    ids=["empty", "invalid", "corrupt", "oversized"],
)
def test_bad_multipart_uploads_return_422(client, payload, message):
    response = client.post(
        "/api/runs",
        files={
            "report_pdf": ("report.pdf", payload, "application/pdf"),
            "noc_pdf": ("noc.pdf", _make_minimal_pdf("HDFC NOC Closed"), "application/pdf"),
        },
    )
    assert response.status_code == 422
    assert set(response.json()) == ENVELOPE_KEYS
    assert response.json()["success"] is False
    assert message in response.json()["error"]


def test_sse_replays_events_for_each_reader_and_envelopes_unknown_run(client, monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    for path in ("events", "export"):
        missing = client.get(f"/api/runs/no-such-run/{path}")
        assert missing.status_code == 404
        assert set(missing.json()) == ENVELOPE_KEYS

    run_id = client.post("/api/runs", json={"sample_id": "day12_guarantor_error"}).json()["data"][
        "run_id"
    ]
    snapshot = _wait(client, run_id, lambda run: run["state"].get("result"))
    url = f"/api/runs/{run_id}/events"
    first = client.get(url)
    assert first.headers["content-type"].startswith("text/event-stream")
    assert "event: end" in first.text
    for cursor in (0, 0, 2):
        stream = client.get(f"{url}?cursor={cursor}")
        frames = [
            json.loads(line[6:]) for line in stream.text.splitlines() if line.startswith("data: ")
        ]
        assert all(set(frame) == ENVELOPE_KEYS and frame["success"] for frame in frames)
        assert [frame["data"] for frame in frames[:-1]] == snapshot["events"][cursor:]
        assert frames[-1]["data"] is None
    assert "raw_report_text" not in snapshot["state"]
    assert "raw_noc_text" not in snapshot["state"]


def test_resume_conflict_before_during_and_after_the_approval(client, monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    start = graph.start
    resume = graph.resume
    started, release_start = Event(), Event()
    resuming, release_resume = Event(), Event()

    def slow_start(*args, **kwargs):
        started.set()
        assert release_start.wait(5)
        return start(*args, **kwargs)

    def slow_resume(*args, **kwargs):
        resuming.set()
        assert release_resume.wait(5)
        return resume(*args, **kwargs)

    monkeypatch.setattr(graph, "start", slow_start)
    monkeypatch.setattr(graph, "resume", slow_resume)
    monkeypatch.setattr(runs, "_runs", {})
    with ThreadPoolExecutor() as pool:
        pending_start = pool.submit(client.post, "/api/runs", json={"sample_id": "day47_auto_loan"})
        try:
            assert started.wait(5)
            (run_id,) = runs._runs
            url = f"/api/runs/{run_id}"
            for response in (client.post(f"{url}/resume", json={}), client.get(f"{url}/export")):
                assert response.status_code == 409
                assert set(response.json()) == ENVELOPE_KEYS
        finally:
            release_start.set()
        assert pending_start.result().status_code == 200
        assert client.get(f"{url}/export").status_code == 409
        first = pool.submit(client.post, f"{url}/resume", json={"consequential_loss_inr": 5})
        try:
            assert resuming.wait(5)
            assert client.get(url).json()["data"]["interrupted"] is False
            duplicate = client.post(f"{url}/resume", json={"consequential_loss_inr": 9})
            assert duplicate.status_code == 409
            assert set(duplicate.json()) == ENVELOPE_KEYS
        finally:
            release_resume.set()
        assert first.result().status_code == 200
    assert client.post(f"{url}/resume", json={}).status_code == 409
    assert client.get(f"{url}/export?format=json").json()["data"]["consequential_loss_inr"] == 5


def test_rapid_runs_evict_old_results_and_keep_trace_isolated(client, monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    monkeypatch.setattr(runs, "_runs", {})
    monkeypatch.setattr(runs, "MAX_RETAINED_RUNS", 2)
    ids = [
        client.post("/api/runs", json={"sample_id": sample}).json()["data"]["run_id"]
        for sample in ("day12_guarantor_error", "day68_settled_card", "day47_auto_loan")
    ]
    assert client.get(f"/api/runs/{ids[0]}/events").status_code == 404
    assert client.get(f"/api/runs/{ids[1]}").json()["data"]["state"]["penalty_inr"] == 3800
    assert client.get(f"/api/runs/{ids[2]}").json()["data"]["state"]["penalty_inr"] == 1700


def test_streamed_body_limit_cannot_be_bypassed_by_omitting_content_length(client, monkeypatch):
    monkeypatch.setattr(runs, "MAX_REQUEST_BYTES", 512)
    chunks = iter([b"--BOUNDARY\r\n", b"x" * 600])
    response = client.post(
        "/api/runs",
        content=chunks,
        headers={"Content-Type": "multipart/form-data; boundary=BOUNDARY"},
    )
    assert response.status_code == 422
    assert response.json() == {
        "success": False,
        "data": None,
        "error": "invalid request: audit upload is too large",
    }
