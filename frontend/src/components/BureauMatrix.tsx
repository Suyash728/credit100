"use client";

import { AlertCircle, CheckCircle2, FileMinus } from "lucide-react";
import type { BureauStatus } from "@/lib/types";

const DEFAULT_BUREAUS: BureauStatus[] = [
  { bureau: "CIBIL", status: "Not uploaded", detail: "Not uploaded", account_mask: null },
  { bureau: "Experian", status: "Not uploaded", detail: "Not uploaded", account_mask: null },
  { bureau: "CRIF High Mark", status: "Not uploaded", detail: "Not uploaded", account_mask: null },
  { bureau: "Equifax", status: "Not uploaded", detail: "Not uploaded", account_mask: null },
];

export default function BureauMatrix({ bureaus }: { bureaus: BureauStatus[] }) {
  const items = bureaus.length > 0 ? bureaus : DEFAULT_BUREAUS;
  const uploadedCount = items.filter((b) => b.status !== "Not uploaded").length;

  return (
    <section aria-labelledby="bureau-matrix-title" className="space-y-2.5">
      <div className="flex items-center justify-between">
        <h2 id="bureau-matrix-title" className="text-sm font-semibold text-foreground">
          4-Bureau Divergence Matrix
        </h2>
        <span className="font-mono text-xs text-slate-600 tabular-nums">
          {uploadedCount} of 4 bureaus ingested
        </span>
      </div>

      <div className="grid grid-cols-4 gap-3">
        {items.map((item) => {
          const isMismatch = item.status === "Mismatch";
          const isMatched = item.status === "Matched";
          return (
            <div
              key={item.bureau}
              className={`rounded-lg border bg-card p-3.5 ${
                isMismatch ? "border-rose-300" : "border-border"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-foreground">{item.bureau}</span>
                {isMismatch ? (
                  <AlertCircle className="h-4 w-4 text-rose-700" aria-hidden="true" />
                ) : isMatched ? (
                  <CheckCircle2 className="h-4 w-4 text-teal-700" aria-hidden="true" />
                ) : (
                  <FileMinus className="h-4 w-4 text-slate-500" aria-hidden="true" />
                )}
              </div>
              <p
                className={`mt-1.5 font-mono text-xs font-medium ${
                  isMismatch ? "text-rose-700" : isMatched ? "text-teal-800" : "text-slate-600"
                }`}
              >
                {item.status === "Not uploaded"
                  ? "Not uploaded"
                  : `${item.status} · ${item.detail}`}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
