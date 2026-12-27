"use client";

import { useRef, useState } from "react";
import { Check, Copy, ExternalLink, X } from "lucide-react";
import { useDialogFocus } from "@/lib/useDialogFocus";
import type { Discrepancy, ResolvedContacts } from "@/lib/types";

type CmsWalkthroughProps = {
  open: boolean;
  onClose: () => void;
  caseId: string;
  disputeDate?: string | null;
  daysElapsed?: number;
  overdueDays?: number;
  penaltyInr: number;
  consequentialLossInr: number;
  totalClaimInr: number;
  ioGateStatus?: string;
  resolvedContacts?: ResolvedContacts;
  discrepancies?: Discrepancy[];
};

type MappedField = {
  id: string;
  label: string;
  value: string;
};

export default function CmsWalkthrough({
  open,
  onClose,
  caseId,
  disputeDate,
  daysElapsed = 0,
  overdueDays = 0,
  penaltyInr,
  consequentialLossInr,
  totalClaimInr,
  ioGateStatus,
  resolvedContacts,
  discrepancies = [],
}: CmsWalkthroughProps) {
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const [copyError, setCopyError] = useState(false);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  useDialogFocus(open, dialogRef, onClose);

  if (!open) return null;

  const lenderName = resolvedContacts?.lender.name ?? "Lender";
  const bureauName = resolvedContacts?.bureau.full_name ?? "Credit Information Company";
  const diffText =
    discrepancies.length > 0
      ? discrepancies
          .map((d) => `${d.bureau} ${d.field}: ${d.report_value} vs NOC ${d.noc_value}`)
          .join("; ")
      : "Bureau tradeline mismatch against bank NOC closure proof.";

  const fields: MappedField[] = [
    {
      id: "entity",
      label: "Regulated Entity",
      value: `${bureauName} & ${lenderName}`,
    },
    {
      id: "category",
      label: "Complaint Category",
      value:
        "Credit Information Companies (CIC) — Delayed Dispute Rectification & Compensation (> 30 Days)",
    },
    {
      id: "dispute_date",
      label: "Dispute Date",
      value: `${disputeDate ?? "Recorded Day-0"} (${daysElapsed} days elapsed, ${overdueDays} days overdue)`,
    },
    {
      id: "claim_amount",
      label: "Statutory Claim ₹",
      value: `₹${totalClaimInr.toLocaleString("en-IN")} (₹${penaltyInr.toLocaleString("en-IN")} statutory @ ₹100/day + ₹${consequentialLossInr.toLocaleString("en-IN")} consequential loss)`,
    },
    {
      id: "io_status",
      label: "Internal Ombudsman Gate",
      value: ioGateStatus || "CIC Internal Ombudsman review verified (RBI/CEPD/2025-26/386)",
    },
    {
      id: "fact_summary",
      label: "Fact Summary",
      value: `Case ${caseId}: ${diffText} Dispute remained unresolved past the 30-day RBI statutory deadline under RBI MD 13154. Claiming ₹${penaltyInr.toLocaleString("en-IN")} statutory delay compensation and ₹${consequentialLossInr.toLocaleString("en-IN")} consequential loss under RB-IOS 2026.`,
    },
  ];

  async function handleCopy(field: MappedField) {
    setCopyError(false);
    try {
      await navigator.clipboard.writeText(field.value);
    } catch {
      setCopyError(true);
      return;
    }
    setCopiedId(field.id);
    setTimeout(() => setCopiedId(null), 1500);
  }

  return (
    <div
      className="fixed inset-x-0 bottom-0 top-14 z-50 flex justify-end bg-slate-950/40"
      role="presentation"
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="cms-guide-title"
        className="flex h-full w-full max-w-[540px] flex-col border-l border-border bg-card"
      >
        <div className="flex items-start justify-between gap-4 border-b border-border px-6 py-4">
          <div>
            <h2 id="cms-guide-title" className="text-base font-bold text-foreground">
              RB-IOS 2026 CMS Filing Guide
            </h2>
            <p className="mt-0.5 text-xs text-slate-600">
              Field-by-field values mapped for submission on{" "}
              <a
                href="https://cms.rbi.org.in"
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-mono font-semibold text-teal-800 underline"
              >
                <span>cms.rbi.org.in</span>
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
            </p>
          </div>
          <button
            type="button"
            data-initial-focus
            onClick={onClose}
            aria-label="Close CMS Filing Guide"
            className="rounded-md p-1 text-slate-600 hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto px-6 py-4">
          {copyError && (
            <p role="alert">Clipboard unavailable. Select the field text to copy it.</p>
          )}
          {fields.map((field) => {
            const isCopied = copiedId === field.id;
            return (
              <div key={field.id} className="rounded-md border border-border bg-background p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-foreground">{field.label}</span>
                  <button
                    type="button"
                    onClick={() => void handleCopy(field)}
                    aria-label={isCopied ? `Copied ${field.label}` : `Copy ${field.label}`}
                    className="inline-flex items-center gap-1 rounded border border-border bg-card px-2 py-0.5 font-mono text-[11px] font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {isCopied ? (
                      <Check className="h-3 w-3 text-teal-700" aria-hidden="true" />
                    ) : (
                      <Copy className="h-3 w-3" aria-hidden="true" />
                    )}
                    <span>{isCopied ? "Copied" : "Copy"}</span>
                  </button>
                </div>
                <p className="mt-1.5 font-mono text-xs leading-relaxed text-slate-700">
                  {field.value}
                </p>
              </div>
            );
          })}
        </div>

        <div className="flex items-center justify-end border-t border-border px-6 py-3">
          <button
            type="button"
            onClick={onClose}
            className="h-9 rounded-md bg-teal-700 px-4 text-xs font-semibold text-white hover:bg-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
