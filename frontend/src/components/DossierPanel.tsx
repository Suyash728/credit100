"use client";

import { useCallback, useState, type KeyboardEvent } from "react";
import { Check, ClipboardList, Copy, Download, ExternalLink } from "lucide-react";
import CmsWalkthrough from "@/components/CmsWalkthrough";
import type { Citation, Discrepancy, ResolvedContacts } from "@/lib/types";

type DossierPanelProps = {
  caseId: string;
  stage?: "stage_1_day0" | "stage_2_overdue";
  dossierMd: string;
  rtiAnnexureMd?: string | null;
  citations: Citation[];
  penaltyInr: number;
  consequentialLossInr: number;
  totalClaimInr: number;
  disputeDate?: string | null;
  daysElapsed?: number;
  overdueDays?: number;
  ioGateStatus?: string;
  discrepancies?: Discrepancy[];
  resolvedContacts?: ResolvedContacts;
};

export default function DossierPanel({
  caseId,
  stage,
  dossierMd,
  rtiAnnexureMd,
  citations,
  penaltyInr,
  consequentialLossInr,
  totalClaimInr,
  disputeDate,
  daysElapsed,
  overdueDays,
  ioGateStatus,
  discrepancies,
  resolvedContacts,
}: DossierPanelProps) {
  const [copied, setCopied] = useState<"dossier" | "rti" | null>(null);
  const [copyError, setCopyError] = useState(false);
  const [copiedChannel, setCopiedChannel] = useState<string | null>(null);
  const [cmsOpen, setCmsOpen] = useState(false);
  const closeCms = useCallback(() => setCmsOpen(false), []);
  const [activeTab, setActiveTab] = useState<"dossier" | "rti">("dossier");
  const isStage1 = stage === "stage_1_day0";
  const showRtiTab = Boolean(rtiAnnexureMd);
  const tabs = [
    { id: "dossier", name: "Statutory Dossier", text: dossierMd },
    { id: "rti", name: "PSU Bank RTI Annexure", text: rtiAnnexureMd },
  ] as const;
  const displayedText = activeTab === "rti" && rtiAnnexureMd ? rtiAnnexureMd : dossierMd;

  async function handleCopy() {
    setCopyError(false);
    try {
      await navigator.clipboard.writeText(displayedText);
      setCopied(activeTab);
      setTimeout(() => setCopied((current) => (current === activeTab ? null : current)), 2000);
    } catch {
      setCopyError(true);
    }
  }

  async function handleCopyText(key: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedChannel(key);
      setTimeout(() => setCopiedChannel(null), 1500);
    } catch {
      setCopiedChannel(null);
    }
  }

  function handleDownload() {
    const url = URL.createObjectURL(
      new Blob([displayedText], { type: "text/markdown;charset=utf-8" }),
    );
    const link = document.createElement("a");
    const suffix = activeTab === "rti" ? "-rti-annexure" : "";
    link.href = url;
    link.download = `credit100-${caseId}${suffix}.md`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function handleTabKey(event: KeyboardEvent<HTMLButtonElement>) {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const next =
      event.key === "Home"
        ? "dossier"
        : event.key === "End"
          ? "rti"
          : activeTab === "rti"
            ? "dossier"
            : "rti";
    setActiveTab(next);
    event.currentTarget.parentElement?.querySelector<HTMLElement>(`#tab-${next}`)?.focus();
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
          {!isStage1 && (
            <button
              type="button"
              onClick={() => setCmsOpen(true)}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-teal-700 bg-teal-50 px-3 text-xs font-semibold text-teal-900 hover:bg-teal-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <ClipboardList className="h-3.5 w-3.5" aria-hidden="true" />
              <span>CMS Filing Guide</span>
            </button>
          )}
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex h-8 items-center gap-1.5 rounded-md border border-border bg-card px-3 text-xs font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {copied === activeTab ? (
              <Check className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
            ) : (
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>
              {copied === activeTab
                ? "Copied"
                : activeTab === "rti"
                  ? "Copy RTI Annexure"
                  : isStage1
                    ? "Copy Notice"
                    : "Copy CMS Summary"}
            </span>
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
            <div className="text-slate-600">Statutory Delay Compensation</div>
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

      {resolvedContacts && (
        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-md border border-border bg-background p-3.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-foreground">
                Lender Nodal Officer · {resolvedContacts.lender.name}
              </span>
              <button
                type="button"
                onClick={() =>
                  void handleCopyText(
                    "lender",
                    `${resolvedContacts.lender.nodal_channel} (${resolvedContacts.lender.grievance_url})`,
                  )
                }
                className="rounded border border-border bg-card px-2 py-0.5 font-mono text-[11px] font-medium text-foreground hover:bg-muted"
              >
                {copiedChannel === "lender" ? "Copied" : "Copy"}
              </button>
            </div>
            <p className="mt-1.5 text-slate-600">{resolvedContacts.lender.nodal_channel}</p>
            <div className="mt-2 flex flex-wrap items-center gap-3 font-mono text-[11px]">
              <a
                href={resolvedContacts.lender.grievance_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-medium text-teal-800 underline"
              >
                <span>Grievance Portal</span>
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
              {resolvedContacts.lender.pno_email && (
                <span className="text-slate-700">{resolvedContacts.lender.pno_email}</span>
              )}
            </div>
          </div>

          <div className="rounded-md border border-border bg-background p-3.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold text-foreground">
                CIC Grievance · {resolvedContacts.bureau.full_name}
              </span>
              <button
                type="button"
                onClick={() =>
                  void handleCopyText(
                    "bureau",
                    `${resolvedContacts.bureau.io_channel} | PNO: ${resolvedContacts.bureau.pno_email} | ${resolvedContacts.bureau.portal_url}`,
                  )
                }
                className="rounded border border-border bg-card px-2 py-0.5 font-mono text-[11px] font-medium text-foreground hover:bg-muted"
              >
                {copiedChannel === "bureau" ? "Copied" : "Copy"}
              </button>
            </div>
            <p className="mt-1.5 text-slate-600">{resolvedContacts.bureau.io_channel}</p>
            <div className="mt-2 flex flex-wrap items-center gap-3 font-mono text-[11px]">
              <a
                href={resolvedContacts.bureau.portal_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-medium text-teal-800 underline"
              >
                <span>CIC Portal</span>
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
              <span className="text-slate-700">{resolvedContacts.bureau.pno_email}</span>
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

      {copyError && (
        <p role="alert" className="text-sm text-rose-800">
          Clipboard unavailable. Select the document text to copy it.
        </p>
      )}

      {showRtiTab && (
        <div
          role="tablist"
          aria-label="Dossier document sections"
          className="flex items-center gap-2 border-b border-border pb-2"
        >
          {tabs.map(({ id, name }) => (
            <button
              key={id}
              role="tab"
              type="button"
              id={`tab-${id}`}
              aria-controls={`panel-${id}`}
              aria-selected={activeTab === id}
              tabIndex={activeTab === id ? 0 : -1}
              onClick={() => setActiveTab(id)}
              onKeyDown={handleTabKey}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors ${
                activeTab === id
                  ? "bg-teal-700 text-white"
                  : "border border-border bg-card text-foreground hover:bg-muted"
              }`}
            >
              {name}
            </button>
          ))}
        </div>
      )}

      {tabs
        .filter(({ text }) => Boolean(text))
        .map(({ id, text }) => (
          <pre
            key={id}
            id={`panel-${id}`}
            role="tabpanel"
            aria-labelledby={showRtiTab ? `tab-${id}` : "dossier-title"}
            hidden={activeTab !== id}
            className="whitespace-pre-wrap break-words rounded-md border border-border bg-background p-4 font-mono text-xs leading-relaxed text-foreground"
          >
            {text}
          </pre>
        ))}

      <CmsWalkthrough
        open={cmsOpen}
        onClose={closeCms}
        caseId={caseId}
        disputeDate={disputeDate}
        daysElapsed={daysElapsed}
        overdueDays={overdueDays}
        penaltyInr={penaltyInr}
        consequentialLossInr={consequentialLossInr}
        totalClaimInr={totalClaimInr}
        ioGateStatus={ioGateStatus}
        resolvedContacts={resolvedContacts}
        discrepancies={discrepancies}
      />
    </section>
  );
}
