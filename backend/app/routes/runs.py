"""Agent runs: /api/runs, /api/runs/{id}, SSE /events, /resume, and /export."""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.datastructures import UploadFile
from starlette.types import Message

from app.agents import graph
from app.envelope import ok
from app.limits import limiter, rate_limit
from app.seed import get_samples
from app.services import extract, ledger, llm, privacy, trace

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


MAX_RETAINED_RUNS = 128
MAX_REQUEST_BYTES = 2 * extract.MAX_PDF_BYTES + 1024 * 1024
MAX_JSON_BYTES = 24 * MAX_INPUT_CHARS + 4096


@dataclass
class AuditRun:
    trace: trace.RunTrace
    status: Literal["running", "interrupted", "finished", "error"] = "running"
    state: dict = field(default_factory=dict)


_runs: dict[str, AuditRun] = {}


def _get_run(run_id: str) -> AuditRun:
    if run := _runs.get(run_id):
        return run
    raise HTTPException(status_code=404, detail="run not found")


def _public_state(out: dict) -> dict:
    private_fields = {"__interrupt__", "raw_report_text", "raw_noc_text"}
    return {key: value for key, value in out.items() if key not in private_fields}


def _limit_body(request: Request, limit: int) -> Request:
    size = request.headers.get("content-length")
    error = HTTPException(status_code=422, detail="invalid request: audit upload is too large")
    if size and size.isdecimal() and int(size) > limit:
        raise error

    received = 0

    async def receive() -> Message:
        nonlocal received
        message = await request.receive()
        received += len(message.get("body", b""))
        if received > limit:
            raise error
        return message

    return Request(request.scope, receive)


async def _read_pdf(value: object) -> bytes | None:
    if value is None:
        return None
    if not isinstance(value, UploadFile):
        raise HTTPException(status_code=422, detail="invalid request: expected a PDF file")
    return await value.read(extract.MAX_PDF_BYTES + 1)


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
    run = _runs[run_id]
    try:
        out = await asyncio.to_thread(fn, *args, **kwargs)
        run.state = _public_state(out)
        if "__interrupt__" in out:
            run.status = "interrupted"
            payload = out["__interrupt__"][0].value if out["__interrupt__"] else {}
            trace.emit(run_id, "human_loss_gate", "waiting", "human", 0, interrupt=payload)
            trace.emit(run_id, "graph", "interrupted")
            return
        run.status = "finished"
        trace.emit(run_id, "graph", "finished", result=out.get("result"))
    except llm.AllTiersFailed:
        run.status = "error"
        trace.emit(run_id, "graph", "error", error="Model service unavailable. Retry the audit.")
    except Exception:
        run.status = "error"
        trace.emit(
            run_id,
            "graph",
            "error",
            error="Audit could not be completed. Check the documents and retry.",
        )
    graph.clear_checkpoint(run_id)
    run.trace.close()


@router.post("/runs")
@limiter.limit(rate_limit)
async def create_run(request: Request, bg: BackgroundTasks):
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    multipart = content_type == "multipart/form-data"
    request = _limit_body(request, MAX_REQUEST_BYTES if multipart else MAX_JSON_BYTES)
    report_pdf_bytes: bytes | None = None
    noc_pdf_bytes: bytes | None = None

    if multipart or content_type == "application/x-www-form-urlencoded":
        async with request.form(
            max_files=2, max_fields=8, max_part_size=4 * MAX_INPUT_CHARS
        ) as form:
            for name in ("report_pdf", "noc_pdf"):
                if len(form.getlist(name)) > 1:
                    raise HTTPException(
                        status_code=422, detail="invalid request: upload one PDF per field"
                    )
            report_pdf_bytes = await _read_pdf(form.get("report_pdf"))
            noc_pdf_bytes = await _read_pdf(form.get("noc_pdf"))
            payload_dict = {
                "sample_id": form.get("sample_id") or None,
                "dispute_date": form.get("dispute_date") or None,
                "ref_date": form.get("ref_date") or None,
                "io_reviewed": _parse_bool(form.get("io_reviewed")),
                "privacy_mode": _parse_bool(form.get("privacy_mode")),
                "report_text": form.get("report_text") or None,
                "noc_text": form.get("noc_text") or None,
            }
        try:
            body = RunIn.model_validate(payload_dict)
        except ValidationError as exc:
            raise HTTPException(
                status_code=422, detail=f"invalid request: {exc.errors()[0]['msg']}"
            ) from exc
    else:
        try:
            raw_json = await request.json()
        except (ValueError, RecursionError) as exc:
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
            raw_report_text = await asyncio.to_thread(
                extract.extract_pdf_text, report_pdf_bytes, max_chars=MAX_INPUT_CHARS
            )
        if noc_pdf_bytes is not None:
            raw_noc_text = await asyncio.to_thread(
                extract.extract_pdf_text, noc_pdf_bytes, max_chars=MAX_INPUT_CHARS
            )
    except extract.PdfExtractionError as exc:
        raise HTTPException(status_code=422, detail=f"invalid request: {exc}") from exc

    if max(len(raw_report_text), len(raw_noc_text)) > MAX_INPUT_CHARS:
        raise HTTPException(
            status_code=422, detail="invalid request: document text exceeds the audit limit"
        )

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
    if len(_runs) >= MAX_RETAINED_RUNS:
        evict = next(
            (rid for rid, entry in _runs.items() if entry.status in {"finished", "error"}), None
        )
        if evict is None:
            evict = next(
                (rid for rid, entry in _runs.items() if entry.status == "interrupted"), None
            )
        if evict is None:
            raise HTTPException(
                status_code=429, detail="too many audits are running; retry shortly"
            )
        del _runs[evict]
        trace.remove_run(evict)
        graph.clear_checkpoint(evict)
    _runs[run_id] = AuditRun(trace.open_run(run_id))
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
    run = _get_run(run_id)
    if run.status != "interrupted":
        raise HTTPException(status_code=409, detail="run is not awaiting approval")
    run.status = "running"
    bg.add_task(
        _run,
        run_id,
        graph.resume,
        run_id,
        approve=body.approve,
        consequential_loss_inr=body.consequential_loss_inr,
        loss_note=privacy.mask_pii(body.loss_note)[0],
    )
    return ok({"run_id": run_id})


@router.get("/runs/{run_id}")
async def get_run(run_id: str):
    run = _get_run(run_id)
    return ok(
        {
            "run_id": run_id,
            "events": run.trace.events(),
            "state": run.state,
            "interrupted": run.status == "interrupted",
        }
    )


@router.get("/runs/{run_id}/events")
async def run_events(run_id: str, cursor: int = Query(default=0, ge=0)):
    run = _get_run(run_id)
    if cursor > len(run.trace.events()):
        raise HTTPException(
            status_code=422, detail="invalid request: trace cursor exceeds event count"
        )

    async def stream():
        async for event in run.trace.stream(cursor):
            if event is None:
                yield ": keepalive\n\n"
            else:
                yield f"data: {json.dumps(ok(event))}\n\n"
        yield f"event: end\ndata: {json.dumps(ok(None))}\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/runs/{run_id}/export")
async def export_run(run_id: str, format: Literal["md", "json"] = Query(default="md")):
    run = _get_run(run_id)
    state = run.state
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
            "rti_annexure_md": state.get("rti_annexure_md"),
            "citations": state.get("citations", []),
        }
    )
