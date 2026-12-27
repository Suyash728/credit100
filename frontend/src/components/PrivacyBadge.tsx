"use client";

import { Lock, ShieldCheck } from "lucide-react";

type PrivacyBadgeProps = {
  privacyMode: boolean;
  envPrivacyForced: boolean;
  locked: boolean;
  onToggle: (next: boolean) => void;
};

export default function PrivacyBadge({
  privacyMode,
  envPrivacyForced,
  locked,
  onToggle,
}: PrivacyBadgeProps) {
  const effective = privacyMode || envPrivacyForced;
  return (
    <button
      type="button"
      role="switch"
      aria-checked={effective}
      aria-label="Privacy Mode"
      disabled={envPrivacyForced || locked}
      onClick={() => onToggle(!privacyMode)}
      title={
        envPrivacyForced
          ? "Privacy Mode is required by the server"
          : effective
            ? "Privacy Mode On: Local GPU Only"
            : "Privacy Mode Off: Cloud calls mask PAN, Aadhaar, and account digits"
      }
      className={`inline-flex h-8 items-center gap-1.5 rounded-md border px-2.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
        effective
          ? "border-teal-700 bg-teal-50 text-teal-900"
          : "border-border bg-card text-foreground hover:bg-muted"
      } disabled:cursor-not-allowed`}
    >
      {effective ? (
        <Lock className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
      ) : (
        <ShieldCheck className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
      )}
      <span>
        {envPrivacyForced
          ? "Privacy Mode: Local GPU (Server)"
          : effective
            ? "Privacy Mode: On (Local GPU)"
            : "Privacy Mode: Off (PII Masked)"}
      </span>
    </button>
  );
}
