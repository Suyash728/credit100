"use client";

import { Activity, CheckCircle2, Clock } from "lucide-react";
import type { TraceEvent } from "@/lib/types";

export type { TraceEvent };

type TracePanelProps = {
  events: TraceEvent[];
  waitingForApproval?: boolean;
  onOpenApproval?: () => void;
};

const READY_PIPELINE = [
  { node: "ingest_and_mask", desc: "Parse PDFs and redact PAN, Aadhaar, and account numbers." },
  { node: "extract_structured", desc: "Extract bureau tradelines, DPD history, and NOC balances." },
  { node: "diff_tradelines", desc: "Cross-verify bureau status against lender closure proof." },
  { node: "check_admissibility", desc: "Compute 30-day RBI SLA breach and ₹100/day penalty." },
];

const tierStyle: Record<string, string> = {
  deterministic: "bg-zinc-100 text-slate-700",
  mock: "bg-zinc-100 text-slate-700",
  groq: "bg-amber-50 text-amber-900",
  gemini: "bg-teal-50 text-teal-900",
  local: "bg-emerald-50 text-emerald-900",
  human: "bg-amber-100 text-amber-950",
};

export default function TracePanel({
  events,
  waitingForApproval = false,
  onOpenApproval,
}: TracePanelProps) {
  // Collapse redundant "start" events once a node finishes, preserving execution order.
  const displayEvents: TraceEvent[] = [];
  const indexByNode = new Map<string, number>();
  for (const ev of events) {
    if (ev.node === "graph" && ev.status === "interrupted") continue;
    const existingIdx = indexByNode.get(ev.node);
    if (existingIdx !== undefined) {
      displayEvents[existingIdx] = ev;
    } else {
      indexByNode.set(ev.node, displayEvents.length);
      displayEvents.push(ev);
    }
  }

  return (
    <aside
      aria-labelledby="trace-title"
      className="flex w-full shrink-0 flex-col justify-between rounded-lg border border-border bg-card p-4 text-sm lg:w-[340px]"
    >
      <div>
        <div className="mb-3 flex items-center justify-between border-b border-border pb-2.5">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-teal-700" aria-hidden="true" />
            <h2 id="trace-title" className="font-semibold text-foreground">
              Agent trace
            </h2>
          </div>
          <span className="font-mono text-xs text-slate-600">
            {displayEvents.length === 0 ? "Ready" : "LangGraph"}
          </span>
        </div>

        {displayEvents.length === 0 ? (
          <div className="space-y-3">
            <p className="sr-only">No audit run started.</p>
            <ol className="space-y-3">
              {READY_PIPELINE.map((step) => (
                <li key={step.node} className="space-y-0.5">
                  <div className="flex items-center justify-between font-mono text-xs">
                    <span className="font-semibold text-foreground">{step.node}</span>
                    <span className="text-slate-600">Ready</span>
                  </div>
                  <p className="text-xs text-slate-600">{step.desc}</p>
                </li>
              ))}
            </ol>
          </div>
        ) : (
          <ol aria-live="polite" aria-relevant="additions" className="space-y-2 font-mono text-xs">
            {displayEvents.map((ev, idx) => {
              const isWaiting = ev.status === "waiting" || ev.status === "interrupted";
              const isError = ev.status === "error";
              return (
                <li
                  key={`${ev.node}-${idx}`}
                  className="space-y-1 border-b border-border/60 pb-2 last:border-b-0"
                >
                  <div className="flex flex-wrap items-center gap-1.5">
                    {isWaiting ? (
                      <Clock className="h-3.5 w-3.5 shrink-0 text-amber-700" aria-hidden="true" />
                    ) : (
                      <CheckCircle2
                        className={`h-3.5 w-3.5 shrink-0 ${
                          isError ? "text-rose-700" : "text-teal-700"
                        }`}
                        aria-hidden="true"
                      />
                    )}
                    <span className="font-semibold text-foreground">{ev.node}</span>
                    <span
                      className={
                        isError
                          ? "font-semibold text-rose-700"
                          : isWaiting
                            ? "font-semibold text-amber-800"
                            : "text-slate-600"
                      }
                    >
                      {ev.status}
                    </span>
                    {ev.tier_used && (
                      <span
                        className={`rounded px-1.5 py-0.5 text-[11px] font-medium ${
                          tierStyle[ev.tier_used] ?? "bg-zinc-100 text-slate-700"
                        }`}
                      >
                        {ev.tier_used}
                      </span>
                    )}
                    {ev.ms > 0 && (
                      <span className="ml-auto shrink-0 tabular-nums text-slate-600">
                        {ev.ms} ms
                      </span>
                    )}
                  </div>
                  {ev.summary && (
                    <p className="pl-5 font-sans text-xs text-slate-600">{ev.summary}</p>
                  )}
                  {ev.error && (
                    <p className="pl-5 font-sans text-xs font-medium text-rose-700">{ev.error}</p>
                  )}
                </li>
              );
            })}
          </ol>
        )}

        {waitingForApproval && onOpenApproval && (
          <div className="mt-4 rounded-md border border-amber-300 bg-amber-50 p-3">
            <p className="mb-2 text-xs font-medium text-amber-950">
              Paused at consequential-loss confirmation gate before RB-IOS synthesis.
            </p>
            <button
              type="button"
              id="open-approval"
              onClick={onOpenApproval}
              className="w-full rounded-md bg-amber-800 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-amber-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              Confirm Loss &amp; Generate Dossier
            </button>
          </div>
        )}
      </div>

      <p className="mt-4 border-t border-border pt-3 font-mono text-[11px] leading-relaxed text-slate-600">
        RBI MD 13154 · RBI/CEPD/2025-26/386 · ₹100/day statutory compensation after 30 calendar
        days.
      </p>
    </aside>
  );
}
