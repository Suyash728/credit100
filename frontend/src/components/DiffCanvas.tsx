"use client";

import { Check, X } from "lucide-react";
import type { Discrepancy, NocRecord, Tradeline } from "@/lib/types";

type DiffCanvasProps = {
  discrepancies: Discrepancy[];
  tradelines: Tradeline[];
  nocRecords: NocRecord[];
};

export default function DiffCanvas({ discrepancies, tradelines, nocRecords }: DiffCanvasProps) {
  const primaryMask = tradelines[0]?.account_mask ?? nocRecords[0]?.account_mask ?? null;

  return (
    <section
      aria-labelledby="diff-canvas-title"
      className="rounded-lg border border-border bg-card"
    >
      <div className="flex items-center justify-between border-b border-border px-5 py-3.5">
        <div>
          <h2 id="diff-canvas-title" className="text-sm font-semibold text-foreground">
            Tradeline vs Bank NOC Forensic Diff Matrix
          </h2>
          <p className="text-xs text-slate-600">
            Field-level comparison between reported credit bureau tradelines and bank closure proof
          </p>
        </div>
        <span
          className={`inline-flex rounded-md px-2.5 py-1 font-mono text-xs font-semibold ${
            discrepancies.length > 0 ? "bg-rose-50 text-rose-800" : "bg-teal-50 text-teal-900"
          }`}
        >
          {discrepancies.length}{" "}
          {discrepancies.length === 1 ? "Mismatch Found" : "Mismatches Found"}
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border bg-muted/60 text-xs font-semibold text-slate-600">
            <tr>
              <th scope="col" className="px-5 py-2.5">
                Forensic Field
              </th>
              <th scope="col" className="px-5 py-2.5">
                Bureau Tradeline
              </th>
              <th scope="col" className="px-5 py-2.5">
                Bank NOC (Ground Truth)
              </th>
              <th scope="col" className="px-5 py-2.5 text-right">
                Audit Verdict
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {discrepancies.map((item, idx) => (
              <tr key={`${item.bureau}-${item.field}-${idx}`}>
                <td className="px-5 py-3 font-medium text-foreground">
                  {item.field}{" "}
                  <span className="font-mono text-xs text-slate-600">({item.bureau})</span>
                </td>
                <td className="px-5 py-3 font-mono text-xs font-semibold text-rose-700 tabular-nums">
                  {item.report_value}
                </td>
                <td className="px-5 py-3 font-mono text-xs text-foreground tabular-nums">
                  {item.noc_value}
                </td>
                <td className="px-5 py-3 text-right">
                  <span className="inline-flex items-center gap-1 rounded bg-rose-50 px-2 py-0.5 font-mono text-xs font-semibold text-rose-800">
                    <X className="h-3 w-3" aria-hidden="true" />
                    Mismatch
                  </span>
                </td>
              </tr>
            ))}
            {primaryMask && (
              <tr>
                <td className="px-5 py-3 font-medium text-foreground">Account Mask</td>
                <td className="px-5 py-3 font-mono text-xs text-foreground tabular-nums">
                  {primaryMask}
                </td>
                <td className="px-5 py-3 font-mono text-xs text-foreground tabular-nums">
                  {nocRecords[0]?.account_mask ?? primaryMask}
                </td>
                <td className="px-5 py-3 text-right">
                  <span className="inline-flex items-center gap-1 rounded bg-teal-50 px-2 py-0.5 font-mono text-xs font-semibold text-teal-900">
                    <Check className="h-3 w-3" aria-hidden="true" />
                    Matched
                  </span>
                </td>
              </tr>
            )}
            {discrepancies.length === 0 && !primaryMask && (
              <tr>
                <td colSpan={4} className="px-5 py-6 text-center text-sm text-slate-600">
                  Awaiting document extraction...
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
