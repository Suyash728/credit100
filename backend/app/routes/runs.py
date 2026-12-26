"""Agent runs: /api/runs, /api/runs/{id}, SSE /events, /resume, and /export."""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, ValidationError

from app.agents import graph
from app.envelope import ok
from app.limits import limiter, rate_limit
from app.seed import get_samples
from app.services import extract, ledger, trace

MAX_INPUT_CHARS = int(os.environ.get("MAX_INPUT_CHARS", "50000"))

router = APIRouter(prefix="/api", tags=["runs"])


class RunIn(BaseModel):
    sample_id: str | None = Field(default=None, max_length=64)
    dispute_date: str | None = Field(default=None, max_length=32)
    ref_date: str | None = Field(default=None, max_length=32)
    io_reviewed: bool = False
    privacy_mode: bool = False
    report_text: str | None = Field(default=None, max_length=MAX_INPUT_CHARS)
    noc_text: str | None = Field(default=None, max_length=MAX_INPUT_CHARS)


class ResumeIn(BaseModel):
    approve: bool = True
    consequential_loss_inr: int = Field(default=0, ge=0, le=ledger.RBIOS_CONSEQUENTIAL_CAP_INR)
    loss_note: str = Field(default="", max_length=1000)


_results: dict[str, dict] = {}
_known_runs: set[str] = set()


def _public_state(out: dict) -> dict:
    return {k: v for k, v in out.items() if k != "__interrupt__"}


def _parse_bool(val: object) -> bool:
    if isinstance(val, bool):
        return val
    return str(val or "").strip().lower() in {"1", "true", "yes", "on"}


def _parse_iso_date(raw: str | None, field_name: str) -> date | None:
    if raw is None or not str(raw).strip():
        return None
    try:
        return date.fromisoformat(str(raw).strip())
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"invalid request: {field_name}: expected YYYY-MM-DD date",
        ) from exc


async def _run(run_id: str, fn, *args, **kwargs) -> None:
    """Background task on the event loop; the (sync) graph runs in a worker thread."""
    try:
        out = await asyncio.to_thread(fn, *args, **kwargs)
        _results[run_id] = out
        if "__interrupt__" in out:
            payload = out["__interrupt__"][0].value if out["__interrupt__"] else {}
            trace.emit(run_id, "human_loss_gate", "waiting", "human", 0, interrupt=payload)
            trace.emit(run_id, "graph", "interrupted")
        else:
            trace.emit(run_id, "graph", "finished", result=out.get("result"))
            trace.close(run_id)
    except Exception as exc:
        trace.emit(run_id, "graph", "error", error=str(exc)[:300])
        trace.close(run_id)


@router.post("/runs")
@limiter.limit(rate_limit)
async def create_run(request: Request, bg: BackgroundTasks):
    content_type = request.headers.get("content-type", "").lower()
    report_pdf_bytes: bytes | None = None
    noc_pdf_bytes: bytes | None = None

    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        try:
            raw_report_file = form.get("report_pdf")
            raw_noc_file = form.get("noc_pdf")
            if isinstance(raw_report_file, UploadFile) or hasattr(raw_report_file, "read"):
                report_pdf_bytes = await raw_report_file.read()  # type: ignore[union-attr]
            if isinstance(raw_noc_file, UploadFile) or hasattr(raw_noc_file, "read"):
                noc_pdf_bytes = await raw_noc_file.read()  # type: ignore[union-attr]
            payload_dict = {
                "sample_id": form.get("sample_id") or None,
                "dispute_date": form.get("dispute_date") or None,
                "ref_date": form.get("ref_date") or None,
                "io_reviewed": _parse_bool(form.get("io_reviewed")),
                "privacy_mode": _parse_bool(form.get("privacy_mode")),
                "report_text": form.get("report_text") or None,
                "noc_text": form.get("noc_text") or None,
            }
        finally:
            await form.close()
        try:
            body = RunIn.model_validate(payload_dict)
        except ValidationError as exc:
            raise HTTPException(
                status_code=422, detail=f"invalid request: {exc.errors()[0]['msg']}"
            ) from exc
    else:
        try:
            raw_json = await request.json()
        except Exception as exc:
            raise HTTPException(
                status_code=422, detail="invalid request: malformed JSON body"
            ) from exc
        if not isinstance(raw_json, dict):
            raise HTTPException(status_code=422, detail="invalid request: expected JSON object")
        try:
            body = RunIn.model_validate(raw_json)
        except ValidationError as exc:
            err = exc.errors()[0]
            where = ".".join(str(p) for p in err.get("loc", ()))
            raise HTTPException(
                status_code=422, detail=f"invalid request: {where}: {err['msg']}"
            ) from exc

    case_id = body.sample_id or "custom_upload"
    raw_report_text = body.report_text or ""
    raw_noc_text = body.noc_text or ""
    dispute_raw = body.dispute_date
    ref_raw = body.ref_date
    io_reviewed = body.io_reviewed

    if body.sample_id:
        sample = next((s for s in get_samples() if s["id"] == body.sample_id), None)
        if sample is None:
            raise HTTPException(status_code=404, detail=f"unknown sample_id: {body.sample_id}")
        raw_report_text = raw_report_text or sample["report_text"]
        raw_noc_text = raw_noc_text or sample["noc_text"]
        if dispute_raw is None:
            dispute_raw = sample["dispute_opened_date"]
        if ref_raw is None:
            ref_raw = sample["ref_date"]
        if not io_reviewed:
            io_reviewed = bool(sample.get("io_reviewed", False))

    try:
        if report_pdf_bytes is not None:
            raw_report_text = extract.extract_pdf_text(report_pdf_bytes, max_mb=10)
        if noc_pdf_bytes is not None:
            raw_noc_text = extract.extract_pdf_text(noc_pdf_bytes, max_mb=10)
    except extract.PdfExtractionError as exc:
        raise HTTPException(status_code=422, detail=f"invalid request: {exc}") from exc

    if not raw_report_text.strip() or not raw_noc_text.strip():
        raise HTTPException(
            status_code=422,
            detail=(
                "invalid request: provide either sample_id or both credit report and NOC documents"
            ),
        )

    parsed_dispute = _parse_iso_date(dispute_raw, "dispute_date")
    parsed_ref = _parse_iso_date(ref_raw, "ref_date") or date.today()
    try:
        ledger.compute_statutory_ledger(parsed_dispute, parsed_ref, io_reviewed)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"invalid request: {exc}") from exc

    run_id = str(uuid.uuid4())
    _known_runs.add(run_id)
    trace.open_run(run_id)
    bg.add_task(
        _run,
        run_id,
        graph.start,
        run_id,
        case_id=case_id,
        raw_report_text=raw_report_text,
        raw_noc_text=raw_noc_text,
        dispute_opened_date=parsed_dispute.isoformat() if parsed_dispute else None,
        ref_date=parsed_ref.isoformat(),
        io_reviewed=io_reviewed,
        privacy_mode=body.privacy_mode,
    )
    return ok({"run_id": run_id, "case_id": case_id})


@router.post("/runs/{run_id}/resume")
@limiter.limit(rate_limit)
async def resume_run(request: Request, run_id: str, body: ResumeIn, bg: BackgroundTasks):
    if run_id not in _results:
        raise HTTPException(status_code=404, detail="unknown or still-running run")
    bg.add_task(
        _run,
        run_id,
        graph.resume,
        run_id,
        approve=body.approve,
        consequential_loss_inr=body.consequential_loss_inr,
        loss_note=body.loss_note,
    )
    return ok({"run_id": run_id})


@router.get("/runs/{run_id}")
async def get_run(run_id: str):
    if run_id not in _known_runs and run_id not in _results:
        raise HTTPException(status_code=404, detail="run not found")
    out = _results.get(run_id) or {}
    events = trace.events(run_id)
    return ok(
        {
            "run_id": run_id,
            "events": events,
            "state": _public_state(out),
            "interrupted": "__interrupt__" in out,
        }
    )


@router.get("/runs/{run_id}/events")
async def run_events(run_id: str):
    if run_id not in _known_runs and run_id not in _results:
        raise HTTPException(status_code=404, detail="run not found")

    async def stream():
        while True:
            ev = await asyncio.to_thread(trace.next_event, run_id)
            if ev is None:
                yield ": keepalive\n\n"
            elif trace.is_done(ev):
                yield "event: end\ndata: {}\n\n"
                return
            else:
                yield f"data: {json.dumps(ev)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.get("/runs/{run_id}/export")
async def export_run(run_id: str, format: Literal["md", "json"] = Query(default="md")):
    if run_id not in _results:
        raise HTTPException(status_code=404, detail="completed run not found")
    state = _public_state(_results[run_id])
    dossier_md = state.get("dossier_md", "")
    if not dossier_md:
        raise HTTPException(status_code=409, detail="dossier not generated yet")
    case_id = state.get("case_id", "credit100")
    if format == "md":
        return Response(
            content=dossier_md,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="credit100-{case_id}.md"'},
        )
    return ok(
        {
            "run_id": run_id,
            "case_id": case_id,
            "stage": state.get("stage"),
            "penalty_inr": state.get("penalty_inr", 0),
            "consequential_loss_inr": state.get("consequential_loss_inr", 0),
            "total_claim_inr": state.get("total_claim_inr", 0),
            "dossier_md": dossier_md,
            "citations": state.get("citations", []),
        }
    )
