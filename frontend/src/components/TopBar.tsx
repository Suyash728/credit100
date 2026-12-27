"use client";

import { Plus, Shield } from "lucide-react";
import PrivacyBadge from "@/components/PrivacyBadge";

type TopBarProps = {
  activeCaseId: string | null;
  activeAccountLabel: string | null;
  backendOnline: boolean | null;
  privacyMode: boolean;
  envPrivacyForced: boolean;
  privacyLocked: boolean;
  onTogglePrivacy: (next: boolean) => void;
  onNewAudit: () => void;
};

export default function TopBar({
  activeCaseId,
  activeAccountLabel,
  backendOnline,
  privacyMode,
  envPrivacyForced,
  privacyLocked,
  onTogglePrivacy,
  onNewAudit,
}: TopBarProps) {
  const hasCase = Boolean(activeCaseId);
  const contextText = hasCase
    ? `Case: ${activeCaseId}${activeAccountLabel ? ` (${activeAccountLabel})` : ""}`
    : "Ready for Audit";

  return (
    <header className="sticky top-0 z-40 h-14 w-full border-b border-border bg-card px-6">
      <div className="mx-auto flex h-full max-w-[1440px] items-center justify-between gap-4">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-md bg-teal-700 text-white">
              <Shield className="h-4 w-4" aria-hidden="true" />
            </span>
            <span className="text-base font-bold tracking-tight text-foreground">Credit100</span>
          </div>
          <span className="h-4 w-px bg-border" aria-hidden="true" />
          <span className="shrink-0 text-sm font-medium text-slate-600">
            Statutory Credit Dispute Auditor
          </span>
          <span
            className={`inline-flex min-w-0 items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-xs font-medium ${
              hasCase
                ? "border-border bg-muted text-foreground"
                : "border-border bg-muted/60 text-slate-600"
            }`}
          >
            {hasCase && (
              <span className="h-1.5 w-1.5 rounded-full bg-rose-700" aria-hidden="true" />
            )}
            <span className="truncate">{contextText}</span>
          </span>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          <PrivacyBadge
            privacyMode={privacyMode}
            envPrivacyForced={envPrivacyForced}
            locked={privacyLocked}
            onToggle={onTogglePrivacy}
          />
          <div
            className="inline-flex h-8 items-center gap-1.5 rounded-md border border-border bg-card px-2.5 text-xs font-medium text-foreground"
            role="status"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                backendOnline === false
                  ? "bg-rose-700"
                  : backendOnline === true
                    ? "bg-teal-700"
                    : "bg-slate-400"
              }`}
              aria-hidden="true"
            />
            <span>
              {backendOnline === false
                ? "Backend Offline"
                : backendOnline === true
                  ? "Backend Online"
                  : "Checking API"}
            </span>
          </div>
          <button
            type="button"
            id="new-audit"
            disabled={!hasCase}
            onClick={onNewAudit}
            className={`inline-flex h-8 items-center gap-1.5 rounded-md px-3 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
              hasCase
                ? "bg-teal-700 text-white hover:bg-teal-800"
                : "border border-border bg-muted text-slate-500 opacity-70"
            }`}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>New Audit</span>
          </button>
        </div>
      </div>
    </header>
  );
}
