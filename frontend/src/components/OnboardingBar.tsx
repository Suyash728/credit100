"use client";

import { useState, type ChangeEvent, type FormEvent } from "react";
import { FileText, Upload } from "lucide-react";
import type { SampleCase } from "@/lib/types";

const MAX_BYTES = 10 * 1024 * 1024;

type OnboardingBarProps = {
  samples: SampleCase[];
  loadingSamples: boolean;
  isSubmitting: boolean;
  onRunSample: (sample: SampleCase) => void;
  onSubmitUpload: (payload: {
    reportPdf: File;
    nocPdf: File;
    disputeDate: string;
    ioReviewed: boolean;
  }) => void;
};

const SAMPLE_METRICS: Record<
  string,
  { badge: string; breach: boolean; metric: string; penalty: string }
> = {
  day47_auto_loan: {
    badge: "Breach · 17 days overdue",
    breach: true,
    metric: "CIBIL Written-Off ₹42,800 vs NOC ₹0",
    penalty: "₹1,700 accrued",
  },
  day12_guarantor_error: {
    badge: "Within Window · 12 days elapsed",
    breach: false,
    metric: "Day-0 Parallel Notice Eligible",
    penalty: "₹0 accrued",
  },
  day68_settled_card: {
    badge: "Breach · 38 days overdue",
    breach: true,
    metric: "SBI Card · CRIF & Equifax 90+ DPD vs Closed ₹0",
    penalty: "₹3,800 accrued",
  },
};

export default function OnboardingBar({
  samples,
  loadingSamples,
  isSubmitting,
  onRunSample,
  onSubmitUpload,
}: OnboardingBarProps) {
  const [reportPdf, setReportPdf] = useState<File | null>(null);
  const [nocPdf, setNocPdf] = useState<File | null>(null);
  const [disputeDate, setDisputeDate] = useState("");
  const [ioReviewed, setIoReviewed] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  function handleFileChange(
    event: ChangeEvent<HTMLInputElement>,
    setter: (file: File | null) => void,
    label: string,
  ) {
    setValidationError(null);
    const file = event.target.files?.[0] ?? null;
    if (!file) {
      setter(null);
      return;
    }
    if (!file.name.toLowerCase().endsWith(".pdf") && file.type !== "application/pdf") {
      setValidationError(`${label} must be a PDF document.`);
      setter(null);
      return;
    }
    if (file.size > MAX_BYTES) {
      setValidationError(`${label} exceeds the 10 MB maximum upload limit.`);
      setter(null);
      return;
    }
    setter(file);
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setValidationError(null);
    if (!reportPdf || !nocPdf) {
      setValidationError("Upload both the Credit Bureau Report PDF and Bank NOC PDF.");
      return;
    }
    if (!disputeDate) {
      setValidationError("Enter the Prior Dispute Date (Day 0) to start the 30-day audit clock.");
      return;
    }
    const todayIso = new Date().toISOString().slice(0, 10);
    if (disputeDate > todayIso) {
      setValidationError("Prior Dispute Date cannot be in the future.");
      return;
    }
    onSubmitUpload({ reportPdf, nocPdf, disputeDate, ioReviewed });
  }

  return (
    <div className="space-y-5">
      <section
        aria-labelledby="upload-heading"
        className="rounded-lg border border-border bg-card p-6"
      >
        <div className="mb-5">
          <h1 id="upload-heading" className="text-xl font-bold tracking-tight text-foreground">
            Audit a Credit Bureau Dispute
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Upload your credit bureau report and bank closure proof to compare tradelines, compute
            ₹100/day statutory compensation past Day 30, and build an RB-IOS 2026 dossier.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <div className="grid grid-cols-2 gap-4">
            <label
              htmlFor="report-pdf-input"
              className="flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed border-border bg-background px-4 py-6 text-center transition-colors hover:border-teal-700"
            >
              <Upload className="mb-2 h-5 w-5 text-teal-700" aria-hidden="true" />
              <span className="text-sm font-semibold text-foreground">
                Credit Bureau Report PDF
              </span>
              <span className="mt-1 text-xs text-slate-600">
                {reportPdf
                  ? `${reportPdf.name} (${(reportPdf.size / 1024).toFixed(0)} KB)`
                  : "CIBIL / Experian / CRIF / Equifax · Max 10 MB"}
              </span>
              <input
                id="report-pdf-input"
                type="file"
                accept=".pdf,application/pdf"
                className="sr-only"
                onChange={(e) => handleFileChange(e, setReportPdf, "Credit Bureau Report PDF")}
              />
            </label>

            <label
              htmlFor="noc-pdf-input"
              className="flex cursor-pointer flex-col items-center justify-center rounded-md border border-dashed border-border bg-background px-4 py-6 text-center transition-colors hover:border-teal-700"
            >
              <FileText className="mb-2 h-5 w-5 text-teal-700" aria-hidden="true" />
              <span className="text-sm font-semibold text-foreground">
                Bank NOC or Closure Certificate PDF
              </span>
              <span className="mt-1 text-xs text-slate-600">
                {nocPdf
                  ? `${nocPdf.name} (${(nocPdf.size / 1024).toFixed(0)} KB)`
                  : "No Objection / Settlement Proof · Max 10 MB"}
              </span>
              <input
                id="noc-pdf-input"
                type="file"
                accept=".pdf,application/pdf"
                className="sr-only"
                onChange={(e) => handleFileChange(e, setNocPdf, "Bank NOC PDF")}
              />
            </label>
          </div>

          <div className="flex flex-wrap items-end justify-between gap-4 border-t border-border pt-4">
            <div className="flex flex-wrap items-center gap-6">
              <div>
                <label
                  htmlFor="dispute-date-input"
                  className="mb-1 block text-xs font-semibold text-foreground"
                >
                  Prior Dispute Date (Day 0)
                </label>
                <input
                  id="dispute-date-input"
                  type="date"
                  value={disputeDate}
                  onChange={(e) => {
                    setDisputeDate(e.target.value);
                    setValidationError(null);
                  }}
                  className="h-9 rounded-md border border-input bg-card px-3 font-mono text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />
              </div>

              <label
                htmlFor="io-reviewed-checkbox"
                className="mt-4 flex cursor-pointer items-center gap-2 text-sm text-foreground"
              >
                <input
                  id="io-reviewed-checkbox"
                  type="checkbox"
                  checked={ioReviewed}
                  onChange={(e) => setIoReviewed(e.target.checked)}
                  className="h-4 w-4 rounded border-border accent-teal-700"
                />
                <span>CIC Internal Ombudsman reviewed or rejected</span>
              </label>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-9 items-center justify-center rounded-md bg-teal-700 px-4 text-sm font-semibold text-white transition-colors hover:bg-teal-800 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {isSubmitting ? "Running Statutory Audit..." : "Run Statutory Audit"}
            </button>
          </div>

          {validationError && (
            <p
              role="alert"
              className="rounded-md border border-rose-300 bg-rose-50 px-3 py-2 text-sm font-medium text-rose-900"
            >
              {validationError}
            </p>
          )}
        </form>
      </section>

      <section aria-labelledby="samples-heading" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 id="samples-heading" className="text-base font-semibold text-foreground">
            Load a Sample Dispute Case
          </h2>
          <span className="text-xs text-slate-600">
            Pre-verified Indian credit bureau &amp; bank NOC fixtures
          </span>
        </div>

        {loadingSamples ? (
          <div className="grid grid-cols-3 gap-4">
            {[0, 1, 2].map((idx) => (
              <div
                key={idx}
                className="h-36 animate-pulse rounded-lg border border-border bg-card p-4"
              />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-3 gap-4">
            {samples.map((sample) => {
              const meta = SAMPLE_METRICS[sample.id];
              return (
                <button
                  key={sample.id}
                  type="button"
                  disabled={isSubmitting}
                  onClick={() => onRunSample(sample)}
                  className="flex flex-col justify-between rounded-lg border border-border bg-card p-4 text-left transition-colors hover:border-teal-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`inline-flex rounded px-2 py-0.5 font-mono text-xs font-semibold ${
                          meta?.breach ? "bg-rose-50 text-rose-800" : "bg-amber-50 text-amber-900"
                        }`}
                      >
                        {meta?.badge ?? sample.expected_stage}
                      </span>
                      <span className="font-mono text-xs text-slate-600 tabular-nums">
                        {sample.account_mask}
                      </span>
                    </div>
                    <div className="text-sm font-semibold text-foreground">{sample.title}</div>
                    <p className="text-xs text-slate-600">{sample.subtitle}</p>
                  </div>

                  <div className="mt-4 flex items-center justify-between border-t border-border pt-2.5 font-mono text-xs tabular-nums">
                    <span className="text-slate-600">{sample.lender}</span>
                    <span
                      className={`font-semibold ${
                        meta?.breach ? "text-rose-700" : "text-slate-700"
                      }`}
                    >
                      {meta?.penalty ?? "Run audit"}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
