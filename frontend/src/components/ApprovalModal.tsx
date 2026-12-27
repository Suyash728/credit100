"use client";

import { useRef, useState, type FormEvent } from "react";
import { X } from "lucide-react";
import { useDialogFocus } from "@/lib/useDialogFocus";

const MAX_CONSEQUENTIAL_LOSS = 3_000_000;

type ApprovalModalProps = {
  open: boolean;
  penaltyInr: number;
  overdueDays: number;
  ioGateStatus: string;
  ioReviewed: boolean;
  submitting: boolean;
  onClose: () => void;
  onConfirm: (payload: { consequentialLossInr: number; lossNote: string }) => void;
};

export default function ApprovalModal({
  open,
  penaltyInr,
  overdueDays,
  ioGateStatus,
  ioReviewed,
  submitting,
  onClose,
  onConfirm,
}: ApprovalModalProps) {
  const [lossInput, setLossInput] = useState("0");
  const [lossNote, setLossNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  useDialogFocus(open, dialogRef, onClose, "#open-approval");

  if (!open) return null;

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const parsed = Number(lossInput);
    if (!Number.isFinite(parsed) || parsed < 0 || !Number.isInteger(parsed)) {
      setError("Enter a valid non-negative rupee amount.");
      return;
    }
    if (parsed > MAX_CONSEQUENTIAL_LOSS) {
      setError(
        `Consequential loss ₹${parsed.toLocaleString("en-IN")} exceeds the RB-IOS 2026 statutory cap of ₹30,00,000.`,
      );
      return;
    }
    setError(null);
    onConfirm({ consequentialLossInr: parsed, lossNote: lossNote.trim() });
  }

  return (
    <div
      className="fixed inset-x-0 bottom-0 top-14 z-50 flex items-center justify-center bg-slate-950/40 p-4"
      role="presentation"
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="approval-modal-title"
        className="max-h-full w-full max-w-[540px] overflow-y-auto rounded-lg border border-border bg-card p-6"
      >
        <div className="flex items-start justify-between gap-4">
          <h2 id="approval-modal-title" className="text-lg font-bold text-foreground">
            Confirm Statutory Claim &amp; Consequential Loss
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close confirmation dialog"
            className="rounded-md p-1 text-slate-600 hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 space-y-2 rounded-md border border-border bg-muted/40 p-3.5 text-sm">
          <div className="flex items-center justify-between gap-3">
            <span className="text-slate-600">Statutory Delay Compensation</span>
            <span className="font-mono font-semibold text-foreground tabular-nums">
              ₹{penaltyInr.toLocaleString("en-IN")} ({overdueDays} days @ ₹100/day)
            </span>
          </div>
          <div className="flex items-center justify-between gap-3">
            <span className="text-slate-600">CIC Internal Ombudsman:</span>
            <span
              className={`font-mono text-xs font-semibold ${
                ioReviewed ? "text-rose-700" : "text-amber-800"
              }`}
            >
              {ioReviewed ? "Rejected / Admissible" : ioGateStatus || "Review Pending"}
            </span>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4" noValidate>
          <div>
            <label
              htmlFor="consequential-loss-input"
              className="mb-1.5 block text-sm font-semibold text-foreground"
            >
              Documented Consequential Loss (₹)
            </label>
            <input
              data-initial-focus
              aria-describedby="consequential-loss-cap"
              aria-invalid={Boolean(error)}
              id="consequential-loss-input"
              type="number"
              min={0}
              step={1}
              value={lossInput}
              onChange={(e) => {
                setLossInput(e.target.value);
                setError(null);
              }}
              className="h-10 w-full rounded-md border border-input bg-card px-3 font-mono text-sm text-foreground tabular-nums focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
            <p id="consequential-loss-cap" className="mt-1 font-mono text-xs text-slate-600">
              RB-IOS 2026 caps consequential loss at ₹30,00,000 and harassment awards at ₹3,00,000.
            </p>
          </div>

          <div>
            <label
              htmlFor="loss-note-input"
              className="mb-1.5 block text-sm font-semibold text-foreground"
            >
              Loss Justification Note
            </label>
            <textarea
              id="loss-note-input"
              rows={3}
              maxLength={1000}
              value={lossNote}
              onChange={(e) => setLossNote(e.target.value)}
              className="w-full rounded-md border border-input bg-card p-3 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
          </div>

          {error && (
            <p
              role="alert"
              className="rounded-md border border-rose-300 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-900"
            >
              {error}
            </p>
          )}

          <div className="flex items-center justify-end gap-2.5 border-t border-border pt-4">
            <button
              type="button"
              onClick={onClose}
              className="h-9 rounded-md border border-border bg-card px-4 text-sm font-medium text-foreground hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="h-9 rounded-md bg-teal-700 px-4 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {submitting ? "Generating Dossier..." : "Confirm & Generate RB-IOS Dossier"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
