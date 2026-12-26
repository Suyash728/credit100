"""LangGraph 2-stage RBI credit-dispute enforcement state machine."""

from __future__ import annotations

import json
import re
import time
from datetime import date
from functools import cache
from pathlib import Path
from typing import Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field, ValidationError

from app.services import diff, directory, extract, ledger, llm, privacy, trace

_RULES_PATH = Path(__file__).resolve().parents[1] / "data" / "rbi_rules.json"


@cache
def load_rbi_rules() -> dict:
    return json.loads(_RULES_PATH.read_text(encoding="utf-8"))


class DossierOutput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    executive_summary: str = Field(min_length=1, max_length=1500)
    body_markdown: str = Field(min_length=1, max_length=12000)
    citation_ids: list[str] = Field(default_factory=list)


class CaseState(TypedDict, total=False):
    run_id: str
    case_id: str
    stage: Literal["stage_1_day0", "stage_2_overdue"]
    raw_report_text: str
    raw_noc_text: str
    privacy_mode: bool
    pii_redactions: dict[str, int]
    report_tradelines: list[dict]
    noc_records: list[dict]
    discrepancies: list[dict]
    bureau_matrix: list[dict]
    dispute_opened_date: str | None
    ref_date: str
    io_reviewed: bool
    days_elapsed: int
    overdue_days: int
    penalty_inr: int
    admissible_for_rbios: bool
    admissibility_reason: str
    io_gate_status: str
    consequential_loss_inr: int
    loss_note: str
    approved: bool
    total_claim_inr: int
    resolved_contacts: dict
    is_psu_bank: bool
    rti_annexure_md: str | None
    dossier_md: str
    citations: list[dict]
    result: str


def _parse_date(raw: str | date | None) -> date | None:
    if raw is None or raw == "":
        return None
    if isinstance(raw, date):
        return raw
    return date.fromisoformat(str(raw))


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        return text[start : end + 1].strip()
    return text.strip()


def _call_dossier_llm(
    state: CaseState,
    node: str,
    system: str,
    user: str,
    *,
    prefer_premium: bool = False,
) -> tuple[DossierOutput | None, str]:
    """Run a schema-validated dossier LLM call with retry-once and tier fallback."""
    local_only = bool(state.get("privacy_mode")) or llm.env_flag("PRIVACY_MODE")
    if llm.env_flag("LLM_MOCK"):
        res = llm.chat(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            privacy_mode=local_only,
        )
        return None, res.tier

    if local_only:
        attempts: list[tuple[str, str | None]] = [("local", None)]
    elif prefer_premium:
        attempts = [
            ("gemini", llm.premium_model()),
            ("groq", None),
            ("local", None),
        ]
    else:
        attempts = [("groq", None), ("gemini", None), ("local", None)]

    errors: list[str] = []
    for tier_name, model_override in attempts:
        for retry in range(2):
            prompt = user if retry == 0 else f"{user}\nReturn ONLY valid JSON matching the schema."
            try:
                res = llm.chat(
                    [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                    privacy_mode=local_only,
                    tiers=(tier_name,),
                    model=model_override,
                    temperature=0.1,
                )
                parsed = DossierOutput.model_validate_json(_strip_json_fences(res.text))
                return parsed, res.tier
            except (ValidationError, json.JSONDecodeError) as exc:
                errors.append(f"{tier_name}[{retry}]: {type(exc).__name__}")
                continue
            except llm.AllTiersFailed as exc:
                errors.append(str(exc))
                break
    raise llm.AllTiersFailed("; ".join(errors))


def ingest_and_mask(state: CaseState) -> CaseState:
    t0 = time.perf_counter()
    trace.emit(state["run_id"], "ingest_and_mask", "start")
    _, r_counts = privacy.mask_pii(state.get("raw_report_text", ""))
    _, n_counts = privacy.mask_pii(state.get("raw_noc_text", ""))
    redactions = {k: r_counts.get(k, 0) + n_counts.get(k, 0) for k in ("pan", "aadhaar", "account")}
    total = sum(redactions.values())
    ms = int((time.perf_counter() - t0) * 1000)
    trace.emit(
        state["run_id"],
        "ingest_and_mask",
        "done",
        "deterministic",
        ms,
        summary=f"Redacted {total} PII identifier(s) (PAN={redactions['pan']}, "
        f"Aadhaar={redactions['aadhaar']}, Account={redactions['account']})",
    )
    return {"pii_redactions": redactions}


def extract_structured(state: CaseState) -> CaseState:
    t0 = time.perf_counter()
    trace.emit(state["run_id"], "extract_structured", "start")
    parsed = extract.parse_case_documents(
        state.get("raw_report_text", ""),
        state.get("raw_noc_text", ""),
        privacy_mode=bool(state.get("privacy_mode", False)),
    )
    ms = int((time.perf_counter() - t0) * 1000)
    trace.emit(
        state["run_id"],
        "extract_structured",
        "done",
        parsed.tier_used,
        ms,
        summary=(
            f"Extracted {len(parsed.report_tradelines)} bureau tradeline(s) and "
            f"{len(parsed.noc_records)} NOC record(s)"
        ),
    )
    return {
        "report_tradelines": [t.model_dump() for t in parsed.report_tradelines],
        "noc_records": [n.model_dump() for n in parsed.noc_records],
        "pii_redactions": parsed.pii_redactions,
    }


def diff_tradelines_node(state: CaseState) -> CaseState:
    t0 = time.perf_counter()
    trace.emit(state["run_id"], "diff_tradelines", "start")
    tradelines = [extract.Tradeline(**t) for t in state.get("report_tradelines", [])]
    nocs = [extract.NocRecord(**n) for n in state.get("noc_records", [])]
    discrepancies = diff.diff_tradelines(tradelines, nocs)
    matrix = diff.build_bureau_matrix(tradelines, nocs)
    primary_lender = (
        nocs[0].lender if nocs else (tradelines[0].lender if tradelines else "Regulated Lender")
    )
    primary_bureau = (
        discrepancies[0].bureau
        if discrepancies
        else (tradelines[0].bureau if tradelines else "CIBIL")
    )
    contacts = directory.resolve_contacts(primary_lender, primary_bureau)
    psu = directory.is_psu_bank(primary_lender)
    rti_md = (
        directory.build_psu_rti_annexure(
            lender_name=contacts.lender.name,
            account_mask=nocs[0].account_mask
            if nocs
            else (tradelines[0].account_mask if tradelines else "XXXX0000"),
            bureau_name=contacts.bureau.full_name,
            closure_date=nocs[0].closure_date if nocs else None,
        )
        if psu
        else None
    )
    ms = int((time.perf_counter() - t0) * 1000)
    trace.emit(
        state["run_id"],
        "diff_tradelines",
        "done",
        "deterministic",
        ms,
        summary=f"Detected {len(discrepancies)} tradeline-vs-NOC discrepancy(ies)",
    )
    return {
        "discrepancies": [d.model_dump() for d in discrepancies],
        "bureau_matrix": [b.model_dump() for b in matrix],
        "resolved_contacts": contacts.model_dump(),
        "is_psu_bank": psu,
        "rti_annexure_md": rti_md,
    }


def check_admissibility(state: CaseState) -> CaseState:
    t0 = time.perf_counter()
    trace.emit(state["run_id"], "check_admissibility", "start")
    dispute_date = _parse_date(state.get("dispute_opened_date"))
    ref_date = _parse_date(state.get("ref_date")) or date.today()
    out = ledger.compute_statutory_ledger(
        dispute_date=dispute_date,
        ref_date=ref_date,
        io_reviewed=bool(state.get("io_reviewed", False)),
    )
    ms = int((time.perf_counter() - t0) * 1000)
    trace.emit(
        state["run_id"],
        "check_admissibility",
        "done",
        "deterministic",
        ms,
        summary=out.admissibility_reason,
    )
    return {
        "stage": out.stage,
        "days_elapsed": out.days_elapsed,
        "overdue_days": out.overdue_days,
        "penalty_inr": out.penalty_inr,
        "admissible_for_rbios": out.admissible_for_rbios,
        "admissibility_reason": out.admissibility_reason,
        "io_gate_status": out.io_gate_status,
        "total_claim_inr": out.total_claim_inr,
    }


def _route_admissibility(
    state: CaseState,
) -> Literal["build_stage1_notices", "compute_penalty_ledger"]:
    return "compute_penalty_ledger" if state.get("admissible_for_rbios") else "build_stage1_notices"


def _format_discrepancies_md(discrepancies: list[dict]) -> str:
    if not discrepancies:
        return "- No field discrepancies detected."
    return "\n".join(
        f"- **{d['bureau']} · {d['field']} ({d['account_mask']})**: "
        f"Bureau reports `{d['report_value']}` vs Bank NOC `{d['noc_value']}`"
        for d in discrepancies
    )


def build_stage1_notices(state: CaseState) -> CaseState:
    t0 = time.perf_counter()
    trace.emit(state["run_id"], "build_stage1_notices", "start")
    rules = load_rbi_rules()
    schema = json.dumps(DossierOutput.model_json_schema())
    system = (
        "Draft an Initial Parallel Lender Nodal Officer & Credit Bureau Rectification Notice "
        "grounded strictly in RBI Credit Information Reporting Directions, 2025 (RBI MD 13154). "
        "Do NOT file an RB-IOS Ombudsman complaint because the 30-day statutory window has not "
        f"expired yet. Return JSON matching: {schema}"
    )
    user = json.dumps(
        {
            "case_id": state.get("case_id"),
            "days_elapsed": state.get("days_elapsed", 0),
            "admissibility_reason": state.get("admissibility_reason"),
            "discrepancies": state.get("discrepancies", []),
            "citations": [f["code"] for f in rules["frameworks"][:1]],
        }
    )
    llm_out, tier = _call_dossier_llm(state, "build_stage1_notices", system, user)
    diff_md = _format_discrepancies_md(state.get("discrepancies", []))
    remaining = max(0, 30 - int(state.get("days_elapsed", 0)))
    contacts = state.get("resolved_contacts") or {}
    lender_info = contacts.get("lender") or {}
    bureau_info = contacts.get("bureau") or {}
    contacts_md = ""
    if lender_info or bureau_info:
        contacts_md = (
            "\n## Statutory Escalation Channels\n"
            f"- **Lender Nodal Officer ({lender_info.get('name', 'Lender')}):** "
            f"{lender_info.get('nodal_channel', '')} ({lender_info.get('grievance_url', '')})\n"
            f"- **CIC Grievance / Internal Ombudsman ({bureau_info.get('full_name', 'CIC')}):** "
            f"{bureau_info.get('io_channel', '')} — Portal: {bureau_info.get('portal_url', '')} | "
            f"PNO: {bureau_info.get('pno_email', '')}\n"
        )
    if llm_out is not None:
        dossier_md = (
            f"# {llm_out.title}\n\n"
            f"> **Admissibility Gate:** {state.get('admissibility_reason')}\n\n"
            f"{llm_out.executive_summary}\n\n"
            f"## Discrepancy Evidence\n{diff_md}\n\n"
            f"{llm_out.body_markdown}\n"
            f"{contacts_md}"
        )
    else:
        dossier_md = (
            f"# Initial Parallel Notice — Lender Nodal Officer & CIC ({state.get('case_id')})\n\n"
            f"> **RB-IOS Pre-Flight Block:** {state.get('admissibility_reason')}\n\n"
            "## Statutory Basis\n"
            "- **RBI MD 13154** (Credit Information Reporting Directions, 2025): "
            "Lender and CIC must resolve this dispute within **30 calendar days** of Day 0; "
            f"**{remaining} calendar day(s)** remain before statutory ₹100/day liability "
            "begins.\n\n"
            f"## Forensic Discrepancies Requiring Rectification\n{diff_md}\n\n"
            "## Required Actions\n"
            "1. Update credit bureau tradeline status and balance to match enclosed Bank NOC.\n"
            "2. Preserve Day-0 dispute acknowledgement timestamp for Day-31 statutory "
            "enforcement.\n"
            f"{contacts_md}"
        )
    citations = [f for f in rules["frameworks"] if f["id"] == "rbi_md_13154"]
    ms = int((time.perf_counter() - t0) * 1000)
    trace.emit(
        state["run_id"],
        "build_stage1_notices",
        "done",
        tier,
        ms,
        summary="Generated Day-0 Lender Nodal + CIC notice (RB-IOS blocked < 30 days)",
    )
    return {
        "dossier_md": dossier_md,
        "citations": citations,
        "result": "stage_1_notice_ready",
    }


def compute_penalty_ledger(state: CaseState) -> CaseState:
    t0 = time.perf_counter()
    trace.emit(state["run_id"], "compute_penalty_ledger", "start")
    dispute_date = _parse_date(state.get("dispute_opened_date"))
    ref_date = _parse_date(state.get("ref_date")) or date.today()
    out = ledger.compute_statutory_ledger(
        dispute_date=dispute_date,
        ref_date=ref_date,
        io_reviewed=bool(state.get("io_reviewed", False)),
    )
    ms = int((time.perf_counter() - t0) * 1000)
    trace.emit(
        state["run_id"],
        "compute_penalty_ledger",
        "done",
        "deterministic",
        ms,
        summary=(
            f"{out.days_elapsed} days elapsed -> {out.overdue_days} overdue days -> "
            f"₹{out.penalty_inr:,} accrued"
        ),
    )
    return {
        "days_elapsed": out.days_elapsed,
        "overdue_days": out.overdue_days,
        "penalty_inr": out.penalty_inr,
        "total_claim_inr": out.total_claim_inr,
    }


def check_internal_ombudsman(state: CaseState) -> CaseState:
    t0 = time.perf_counter()
    trace.emit(state["run_id"], "check_internal_ombudsman", "start")
    reviewed = bool(state.get("io_reviewed", False))
    status = (
        "CIC Internal Ombudsman reviewed/rejected — RB-IOS 2026 escalation ready "
        "(RBI/CEPD/2025-26/386, 14 Jan 2026)"
        if reviewed
        else "CIC Internal Ombudsman review missing — demand mandatory IO escalation "
        "under RBI/CEPD/2025-26/386 (14 Jan 2026)"
    )
    ms = int((time.perf_counter() - t0) * 1000)
    trace.emit(
        state["run_id"],
        "check_internal_ombudsman",
        "done",
        "deterministic",
        ms,
        summary=status,
    )
    return {"io_gate_status": status}


def human_loss_gate(state: CaseState) -> CaseState:
    payload = {
        "case_id": state.get("case_id"),
        "days_elapsed": state.get("days_elapsed", 0),
        "overdue_days": state.get("overdue_days", 0),
        "penalty_inr": state.get("penalty_inr", 0),
        "io_reviewed": bool(state.get("io_reviewed", False)),
        "io_gate_status": state.get("io_gate_status", ""),
        "max_consequential_inr": ledger.RBIOS_CONSEQUENTIAL_CAP_INR,
        "max_harassment_inr": ledger.RBIOS_HARASSMENT_CAP_INR,
    }
    decision = interrupt(payload)
    if isinstance(decision, dict):
        approved = bool(decision.get("approve", True))
        loss = int(decision.get("consequential_loss_inr", 0) or 0)
        note = str(decision.get("loss_note", "")).strip()
    else:
        approved = bool(decision)
        loss = 0
        note = ""

    dispute_date = _parse_date(state.get("dispute_opened_date"))
    ref_date = _parse_date(state.get("ref_date")) or date.today()
    out = ledger.compute_statutory_ledger(
        dispute_date=dispute_date,
        ref_date=ref_date,
        io_reviewed=bool(state.get("io_reviewed", False)),
        consequential_loss_inr=loss if approved else 0,
    )
    trace.emit(
        state["run_id"],
        "human_loss_gate",
        "approved" if approved else "rejected",
        "human",
        0,
        summary=(
            f"Confirmed consequential loss ₹{out.consequential_loss_inr:,} "
            f"(total claim ₹{out.total_claim_inr:,})"
            if approved
            else "Escalation cancelled by borrower"
        ),
    )
    return {
        "approved": approved,
        "consequential_loss_inr": out.consequential_loss_inr,
        "loss_note": note,
        "total_claim_inr": out.total_claim_inr,
    }


def synthesize_rbios_pack(state: CaseState) -> CaseState:
    t0 = time.perf_counter()
    trace.emit(state["run_id"], "synthesize_rbios_pack", "start")
    rules = load_rbi_rules()
    citations = rules["frameworks"]

    if not state.get("approved"):
        ms = int((time.perf_counter() - t0) * 1000)
        trace.emit(
            state["run_id"],
            "synthesize_rbios_pack",
            "done",
            "deterministic",
            ms,
            summary="RB-IOS 2026 escalation cancelled by user",
        )
        return {
            "dossier_md": "# Escalation Cancelled\n\nBorrower declined RB-IOS 2026 CMS generation.",
            "citations": citations,
            "result": "action cancelled",
        }

    schema = json.dumps(DossierOutput.model_json_schema())
    system = (
        "Generate a formal RB-IOS 2026 CMS Ombudsman Complaint Pack for an Indian borrower. "
        "Anchor strictly on the supplied deterministic ledger numbers (do not alter rupee "
        "amounts or day counts) and cite RBI MD 13154, RBI MD 13276 (14 Jan 2026), RB-IOS 2026 "
        "(1 Jul 2026), and RBI PR1042 (31 Aug 2026). Return JSON matching: "
        f"{schema}"
    )
    user = json.dumps(
        {
            "case_id": state.get("case_id"),
            "days_elapsed": state.get("days_elapsed"),
            "overdue_days": state.get("overdue_days"),
            "penalty_inr": state.get("penalty_inr"),
            "consequential_loss_inr": state.get("consequential_loss_inr", 0),
            "loss_note": state.get("loss_note", ""),
            "total_claim_inr": state.get("total_claim_inr"),
            "io_gate_status": state.get("io_gate_status"),
            "discrepancies": state.get("discrepancies", []),
        }
    )
    llm_out, tier = _call_dossier_llm(
        state, "synthesize_rbios_pack", system, user, prefer_premium=True
    )
    diff_md = _format_discrepancies_md(state.get("discrepancies", []))
    penalty_inr = int(state.get("penalty_inr", 0))
    loss_inr = int(state.get("consequential_loss_inr", 0))
    total_inr = int(state.get("total_claim_inr", penalty_inr + loss_inr))
    loss_note = state.get("loss_note") or "Documented credit denial / higher borrowing cost."

    ledger_block = (
        "## Deterministic Statutory Compensation Ledger\n"
        f"- **Days Elapsed Since Day 0:** {state.get('days_elapsed')} days\n"
        f"- **Overdue Days Past 30-Day Window:** {state.get('overdue_days')} days\n"
        f"- **Statutory Compensation (@ ₹100/calendar day):** ₹{penalty_inr:,}\n"
        f"- **Consequential Loss Claimed (RB-IOS Cap ₹30,00,000):** ₹{loss_inr:,} "
        f"({loss_note})\n"
        f"- **Total Statutory & Consequential Claim:** **₹{total_inr:,}**\n"
        f"- **CIC Internal Ombudsman Gate:** {state.get('io_gate_status')}\n"
    )
    citations_block = "## Controlling Regulatory Citations\n" + "\n".join(
        f"- **{c['code']}** — {c['title']} ({c['url']})" for c in citations
    )

    contacts = state.get("resolved_contacts") or {}
    lender_info = contacts.get("lender") or {}
    bureau_info = contacts.get("bureau") or {}
    contacts_block = ""
    if lender_info or bureau_info:
        contacts_block = (
            "\n## Resolved Statutory Nodal & CIC Channels\n"
            f"- **Lender Nodal Officer ({lender_info.get('name', 'Lender')}):** "
            f"{lender_info.get('nodal_channel', '')} ({lender_info.get('grievance_url', '')})\n"
            f"- **CIC Internal Ombudsman ({bureau_info.get('full_name', 'CIC')}):** "
            f"{bureau_info.get('io_channel', '')} | PNO: {bureau_info.get('pno_email', '')} "
            f"({bureau_info.get('portal_url', '')})\n"
        )

    if llm_out is not None:
        dossier_md = (
            f"# {llm_out.title}\n\n"
            f"{llm_out.executive_summary}\n\n"
            f"{ledger_block}\n"
            f"## Forensic Tradeline-vs-NOC Discrepancies\n{diff_md}\n\n"
            f"{llm_out.body_markdown}\n\n"
            f"{contacts_block}\n"
            f"{citations_block}\n"
        )
    else:
        dossier_md = (
            f"# RB-IOS 2026 Ombudsman CMS Complaint Pack — {state.get('case_id')}\n\n"
            f"{ledger_block}\n"
            f"## Forensic Tradeline-vs-NOC Discrepancies\n{diff_md}\n\n"
            "## Precedent & Enforcement Relief Requested\n"
            "- Immediate correction of the disputed credit bureau tradeline(s) to match the "
            "lender's No Objection / Closure Certificate.\n"
            f"- Mandatory credit of **₹{penalty_inr:,}** statutory delay compensation "
            "(noting **RBI PR1042** dated 31 Aug 2026 levying ₹34,91,800 in penalties across "
            "TransUnion CIBIL, CRIF High Mark, and Equifax for delayed compensation).\n"
            f"- Adjudication of **₹{loss_inr:,}** consequential loss under **RB-IOS 2026**.\n\n"
            f"{contacts_block}\n"
            f"{citations_block}\n"
        )

    ms = int((time.perf_counter() - t0) * 1000)
    trace.emit(
        state["run_id"],
        "synthesize_rbios_pack",
        "done",
        tier,
        ms,
        summary=f"Synthesized RB-IOS 2026 CMS pack (claim ₹{total_inr:,})",
    )
    return {
        "dossier_md": dossier_md,
        "citations": citations,
        "result": "rbios_dossier_ready",
    }


def build():
    g = StateGraph(CaseState)
    nodes = [
        ("ingest_and_mask", ingest_and_mask),
        ("extract_structured", extract_structured),
        ("diff_tradelines", diff_tradelines_node),
        ("check_admissibility", check_admissibility),
        ("build_stage1_notices", build_stage1_notices),
        ("compute_penalty_ledger", compute_penalty_ledger),
        ("check_internal_ombudsman", check_internal_ombudsman),
        ("human_loss_gate", human_loss_gate),
        ("synthesize_rbios_pack", synthesize_rbios_pack),
    ]
    for name, fn in nodes:
        g.add_node(name, fn)

    g.add_edge(START, "ingest_and_mask")
    g.add_edge("ingest_and_mask", "extract_structured")
    g.add_edge("extract_structured", "diff_tradelines")
    g.add_edge("diff_tradelines", "check_admissibility")
    g.add_conditional_edges(
        "check_admissibility",
        _route_admissibility,
        {
            "build_stage1_notices": "build_stage1_notices",
            "compute_penalty_ledger": "compute_penalty_ledger",
        },
    )
    g.add_edge("build_stage1_notices", END)
    g.add_edge("compute_penalty_ledger", "check_internal_ombudsman")
    g.add_edge("check_internal_ombudsman", "human_loss_gate")
    g.add_edge("human_loss_gate", "synthesize_rbios_pack")
    g.add_edge("synthesize_rbios_pack", END)
    return g.compile(checkpointer=InMemorySaver())


GRAPH = build()


def start(
    run_id: str,
    *,
    case_id: str,
    raw_report_text: str,
    raw_noc_text: str,
    dispute_opened_date: str | None,
    ref_date: str | None = None,
    io_reviewed: bool = False,
    privacy_mode: bool = False,
) -> dict:
    cfg = {"configurable": {"thread_id": run_id}}
    init_state: CaseState = {
        "run_id": run_id,
        "case_id": case_id,
        "raw_report_text": raw_report_text,
        "raw_noc_text": raw_noc_text,
        "dispute_opened_date": dispute_opened_date,
        "ref_date": ref_date or date.today().isoformat(),
        "io_reviewed": io_reviewed,
        "privacy_mode": privacy_mode,
    }
    return GRAPH.invoke(init_state, cfg)


def resume(
    run_id: str,
    *,
    approve: bool = True,
    consequential_loss_inr: int = 0,
    loss_note: str = "",
) -> dict:
    cfg = {"configurable": {"thread_id": run_id}}
    return GRAPH.invoke(
        Command(
            resume={
                "approve": approve,
                "consequential_loss_inr": consequential_loss_inr,
                "loss_note": loss_note,
            }
        ),
        cfg,
    )
