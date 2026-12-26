"use client";

import { useState } from "react";
import { Check, Copy, Download, ExternalLink } from "lucide-react";
import { API } from "@/lib/api";
import type { Citation } from "@/lib/types";

type DossierPanelProps = {
  runId: string;
  caseId: string;
  stage?: "stage_1_day0" | "stage_2_overdue";
  dossierMd: string;
  citations: Citation[];
  penaltyInr: number;
  consequentialLossInr: number;
  totalClaimInr: number;
};

export default function DossierPanel({
  runId,
  caseId,
  stage,
  dossierMd,
  citations,
  penaltyInr,
  consequentialLossInr,
  totalClaimInr,
}: DossierPanelProps) {
  const [copied, setCopied] = useState(false);
  const isStage1 = stage === "stage_1_day0";

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(dossierMd);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  function handleDownload() {
    const url = `${API}/api/runs/${runId}/export?format=md`;
    const link = document.createElement("a");
    link.href = url;
    link.download = `credit100-${caseId}.md`;
    document.body.appendChild(link);
    link.click();
    link.remove();
  }

  return (
    <section
      aria-labelledby="dossier-title"
      className="rounded-lg border border-border bg-card p-5 space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border pb-3.5">
        <div>
          <h2 id="dossier-title" className="text-base font-bold text-foreground">
            {isStage1
              ? "Initial Parallel Notice — Lender Nodal Officer & CIC"
              : "RB-IOS 2026 CMS Filing Pack"}
          </h2>
          <p className="mt-0.5 text-xs text-slate-600">
            {isStage1
              ? "Premature Ombudsman escalation blocked (< 30 days). Issue parallel notice to lock Day-0 clock."
              : "Structured statutory complaint grounded in verified RBI Master Directions and deterministic ledger."}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex h-8 items-center gap-1.5 rounded-md border border-border bg-card px-3 text-xs font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {copied ? (
              <Check className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
            ) : (
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>{copied ? "Copied" : "Copy CMS Summary"}</span>
          </button>
          <button
            type="button"
            onClick={handleDownload}
            className="inline-flex h-8 items-center gap-1.5 rounded-md bg-teal-700 px-3 text-xs font-semibold text-white hover:bg-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Download Markdown (.md)</span>
          </button>
        </div>
      </div>

      {!isStage1 && (
        <div className="grid grid-cols-3 gap-3 rounded-md border border-border bg-muted/40 p-3.5 font-mono text-xs tabular-nums">
          <div>
            <div className="text-slate-600">Statutory Penalty</div>
            <div className="mt-0.5 text-sm font-bold text-foreground">
              ₹{penaltyInr.toLocaleString("en-IN")}
            </div>
          </div>
          <div>
            <div className="text-slate-600">Consequential Loss</div>
            <div className="mt-0.5 text-sm font-bold text-foreground">
              ₹{consequentialLossInr.toLocaleString("en-IN")}
            </div>
          </div>
          <div>
            <div className="text-slate-600">Total Claim Value</div>
            <div className="mt-0.5 text-sm font-bold text-teal-800">
              ₹{totalClaimInr.toLocaleString("en-IN")}
            </div>
          </div>
        </div>
      )}

      {citations.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-slate-600">Citations:</span>
          {citations.map((c) => (
            <a
              key={c.id}
              href={c.url}
              target="_blank"
              rel="noopener noreferrer"
              title={c.title}
              className="inline-flex items-center gap-1 rounded-md border border-teal-200 bg-teal-50 px-2.5 py-1 font-mono text-xs font-semibold text-teal-900 hover:bg-teal-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <span>{c.code}</span>
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          ))}
        </div>
      )}

      <pre
        role="status"
        aria-live="polite"
        aria-label="Generated statutory dossier"
        className="whitespace-pre-wrap rounded-md border border-border bg-background p-4 font-mono text-xs leading-relaxed text-foreground"
      >
        {dossierMd}
      </pre>
    </section>
  );
}
