"use client";

import { AlertTriangle, CheckCircle2, Scale } from "lucide-react";

type PenaltyTickerProps = {
  daysElapsed: number;
  overdueDays: number;
  penaltyInr: number;
  disputeDate?: string | null;
  refDate?: string;
  isAdmissible?: boolean;
  ioGateStatus?: string;
  ioReviewed?: boolean;
};

export default function PenaltyTicker({
  daysElapsed,
  overdueDays,
  penaltyInr,
  disputeDate,
  refDate,
  isAdmissible = false,
  ioGateStatus,
  ioReviewed,
}: PenaltyTickerProps) {
  const isOverdue = overdueDays > 0;
  const pct = Math.min(100, Math.round((daysElapsed / Math.max(daysElapsed, 45)) * 100));
  const deadlinePct = Math.min(100, Math.round((30 / Math.max(daysElapsed, 45)) * 100));

  return (
    <section
      aria-label="Statutory resolution timeline and ₹100 per day compensation ledger"
      className="rounded-lg border border-border bg-card px-6 py-4"
    >
      <div className="flex items-center justify-between gap-8">
        <div className="min-w-0 flex-1 space-y-2.5">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-sm font-semibold text-foreground">Statutory Resolution Clock</h2>
            <span className="text-xs text-slate-600">RBI 30-Calendar-Day Mandate</span>
            {isOverdue ? (
              <span className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-rose-50 px-2 py-0.5 font-mono text-xs font-semibold text-rose-800">
                <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                Breach · +{overdueDays} Days Overdue
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 font-mono text-xs font-semibold text-amber-900">
                {isAdmissible ? "Day 30 Deadline Reached" : "Within 30-Day Statutory Window"}
              </span>
            )}
          </div>

          <div className="relative h-2.5 w-full overflow-hidden rounded-full bg-zinc-200">
            <div
              className="h-full bg-teal-700"
              style={{ width: `${Math.min(pct, deadlinePct)}%` }}
            />
            {isOverdue && (
              <div
                className="absolute inset-y-0 bg-rose-700"
                style={{ left: `${deadlinePct}%`, right: `${100 - pct}%` }}
              />
            )}
            <div
              data-testid="deadline-tick"
              className="absolute top-0 h-full w-0.5 -translate-x-1/2 bg-slate-900"
              style={{ left: `${deadlinePct}%` }}
              title="Day 30 Statutory Deadline"
            />
          </div>

          <div className="relative flex items-center justify-between font-mono text-xs text-slate-600 tabular-nums">
            <span>Day 0 ({disputeDate ?? "Pending"})</span>
            <span
              data-testid="deadline-label"
              className="absolute -translate-x-1/2 whitespace-nowrap font-semibold text-teal-800"
              style={{ left: `${deadlinePct}%` }}
            >
              Day 30 Deadline
            </span>
            <span className={isOverdue ? "font-semibold text-rose-700" : "text-slate-600"}>
              {daysElapsed > 0 ? `Day ${daysElapsed} Audit` : "Audit Date"} ({refDate ?? "Today"})
            </span>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-7 border-l border-border pl-7">
          <div>
            <div className="text-xs font-medium text-slate-600">Days Elapsed</div>
            <div className="mt-0.5 font-mono text-2xl font-bold text-foreground tabular-nums">
              {daysElapsed}
            </div>
          </div>
          <div>
            <div className="text-xs font-medium text-slate-600">Days Overdue</div>
            <div
              className={`mt-0.5 font-mono text-2xl font-bold tabular-nums ${
                overdueDays > 0 ? "text-rose-700" : "text-foreground"
              }`}
            >
              {overdueDays}
            </div>
          </div>
          <div>
            <div className="text-xs font-medium text-slate-600">
              Delay Compensation (@ ₹100/day)
            </div>
            <div
              data-testid="penalty-amount"
              className={`mt-0.5 font-mono text-2xl font-bold tabular-nums ${
                penaltyInr > 0 ? "text-rose-700" : "text-foreground"
              }`}
            >
              ₹{penaltyInr.toLocaleString("en-IN")}
            </div>
          </div>

          <div className="flex flex-col items-end gap-1.5">
            <span
              className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs font-semibold ${
                isAdmissible
                  ? "border-teal-200 bg-teal-50 text-teal-900"
                  : "border-amber-200 bg-amber-50 text-amber-900"
              }`}
            >
              <Scale className="h-3.5 w-3.5" aria-hidden="true" />
              {isAdmissible ? "RB-IOS 2026 Admissible" : "Day-0 Notice Only"}
            </span>
            {ioGateStatus && (
              <span className="inline-flex items-center gap-1 text-xs text-slate-600">
                <CheckCircle2
                  className={`h-3 w-3 ${ioReviewed ? "text-teal-700" : "text-amber-700"}`}
                  aria-hidden="true"
                />
                {ioReviewed ? "CIC IO Gate Satisfied" : "CIC IO Review Pending"}
              </span>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
