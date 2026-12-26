"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import ApprovalModal from "@/components/ApprovalModal";
import BureauMatrix from "@/components/BureauMatrix";
import DiffCanvas from "@/components/DiffCanvas";
import DossierPanel from "@/components/DossierPanel";
import OnboardingBar from "@/components/OnboardingBar";
import PenaltyTicker from "@/components/PenaltyTicker";
import TopBar from "@/components/TopBar";
import TracePanel from "@/components/TracePanel";
import { api, apiForm, postJson } from "@/lib/api";
import { streamEvents } from "@/lib/sse";
import type { HealthStatus, RunSnapshot, RunState, SampleCase, TraceEvent } from "@/lib/types";

export default function Home() {
  const [samples, setSamples] = useState<SampleCase[]>([]);
  const [loadingSamples, setLoadingSamples] = useState(true);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [envPrivacyForced, setEnvPrivacyForced] = useState(false);
  const [privacyMode, setPrivacyMode] = useState(false);

  const [runId, setRunId] = useState<string | null>(null);
  const [activeCaseId, setActiveCaseId] = useState<string | null>(null);
  const [activeAccountLabel, setActiveAccountLabel] = useState<string | null>(null);
  const [events, setEvents] = useState<TraceEvent[]>([]);
  const [runState, setRunState] = useState<RunState>({});
  const [waitingApproval, setWaitingApproval] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const stopStreamRef = useRef<(() => void) | null>(null);
  const pollTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const clearTimers = useCallback(() => {
    stopStreamRef.current?.();
    stopStreamRef.current = null;
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  const loadHealthAndSamples = useCallback(async () => {
    try {
      const [health, sampleList] = await Promise.all([
        api<HealthStatus>("/health"),
        api<SampleCase[]>("/api/samples"),
      ]);
      setBackendOnline(health.status === "up");
      setEnvPrivacyForced(health.privacy_mode);
      if (health.privacy_mode) setPrivacyMode(true);
      setSamples(sampleList);
      setError(null);
    } catch (e) {
      setBackendOnline(false);
      setError(
        e instanceof Error
          ? `Backend API unreachable (${e.message}). Start the FastAPI server and retry.`
          : "Backend API unreachable.",
      );
    } finally {
      setLoadingSamples(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const [health, sampleList] = await Promise.all([
          api<HealthStatus>("/health"),
          api<SampleCase[]>("/api/samples"),
        ]);
        if (!active) return;
        setBackendOnline(health.status === "up");
        setEnvPrivacyForced(health.privacy_mode);
        if (health.privacy_mode) setPrivacyMode(true);
        setSamples(sampleList);
        setError(null);
      } catch (e) {
        if (!active) return;
        setBackendOnline(false);
        setError(
          e instanceof Error
            ? `Backend API unreachable (${e.message}). Start the FastAPI server and retry.`
            : "Backend API unreachable.",
        );
      } finally {
        if (active) setLoadingSamples(false);
      }
    })();
    return () => {
      active = false;
      clearTimers();
    };
  }, [clearTimers]);

  const syncRunSnapshot = useCallback(
    async (id: string) => {
      try {
        const snap = await api<RunSnapshot>(`/api/runs/${id}`);
        setEvents(snap.events);
        setRunState(snap.state);
        if (snap.interrupted) {
          setWaitingApproval(true);
          setModalOpen(true);
          setIsSubmitting(false);
          clearTimers();
        } else if (snap.state.result) {
          setWaitingApproval(false);
          setModalOpen(false);
          setIsSubmitting(false);
          clearTimers();
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
        setIsSubmitting(false);
        clearTimers();
      }
    },
    [clearTimers],
  );

  const startPollingFallback = useCallback(
    (id: string) => {
      if (pollTimerRef.current) return;
      void syncRunSnapshot(id);
      pollTimerRef.current = setInterval(() => {
        void syncRunSnapshot(id);
      }, 250);
    },
    [syncRunSnapshot],
  );

  const listenToRun = useCallback(
    (id: string) => {
      clearTimers();
      stopStreamRef.current = streamEvents(`/api/runs/${id}/events`, {
        onMessage: (raw) => {
          const ev = JSON.parse(raw) as TraceEvent;
          setEvents((prev) => [...prev, ev]);
          if (ev.node === "graph" && ev.status === "interrupted") {
            void syncRunSnapshot(id);
          } else if (ev.node === "graph" && ev.status === "finished") {
            void syncRunSnapshot(id);
          } else if (ev.node === "graph" && ev.status === "error") {
            setError(ev.error ?? "Audit run failed.");
            setIsSubmitting(false);
          }
        },
        onEnd: () => {
          void syncRunSnapshot(id);
        },
        onError: () => {
          startPollingFallback(id);
        },
      });
    },
    [clearTimers, startPollingFallback, syncRunSnapshot],
  );

  async function handleRunSample(sample: SampleCase) {
    setError(null);
    setIsSubmitting(true);
    setEvents([]);
    setRunState({});
    setWaitingApproval(false);
    setModalOpen(false);
    setActiveCaseId(sample.id);
    setActiveAccountLabel(`${sample.lender} ${sample.account_mask}`);
    try {
      const res = await api<{ run_id: string; case_id: string }>(
        "/api/runs",
        postJson({ sample_id: sample.id, privacy_mode: privacyMode || envPrivacyForced }),
      );
      setRunId(res.run_id);
      listenToRun(res.run_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setIsSubmitting(false);
      setActiveCaseId(null);
      setActiveAccountLabel(null);
    }
  }

  async function handleSubmitUpload(payload: {
    reportPdf: File;
    nocPdf: File;
    disputeDate: string;
    ioReviewed: boolean;
  }) {
    setError(null);
    setIsSubmitting(true);
    setEvents([]);
    setRunState({});
    setWaitingApproval(false);
    setModalOpen(false);
    setActiveCaseId("custom_upload");
    setActiveAccountLabel(payload.reportPdf.name);
    try {
      const form = new FormData();
      form.append("report_pdf", payload.reportPdf);
      form.append("noc_pdf", payload.nocPdf);
      form.append("dispute_date", payload.disputeDate);
      form.append("io_reviewed", String(payload.ioReviewed));
      form.append("privacy_mode", String(privacyMode || envPrivacyForced));
      const res = await apiForm<{ run_id: string; case_id: string }>("/api/runs", form);
      setRunId(res.run_id);
      listenToRun(res.run_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setIsSubmitting(false);
      setActiveCaseId(null);
      setActiveAccountLabel(null);
    }
  }

  async function handleConfirmApproval(payload: {
    consequentialLossInr: number;
    lossNote: string;
  }) {
    if (!runId) return;
    setError(null);
    setIsSubmitting(true);
    setModalOpen(false);
    setWaitingApproval(false);
    try {
      await api<{ run_id: string }>(
        `/api/runs/${runId}/resume`,
        postJson({
          approve: true,
          consequential_loss_inr: payload.consequentialLossInr,
          loss_note: payload.lossNote,
        }),
      );
      startPollingFallback(runId);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setIsSubmitting(false);
    }
  }

  function handleReset() {
    clearTimers();
    setRunId(null);
    setActiveCaseId(null);
    setActiveAccountLabel(null);
    setEvents([]);
    setRunState({});
    setWaitingApproval(false);
    setModalOpen(false);
    setIsSubmitting(false);
    setError(null);
  }

  const hasActiveRun = Boolean(runId || activeCaseId);

  return (
    <div className="min-h-screen bg-background text-foreground">
      <TopBar
        activeCaseId={activeCaseId}
        activeAccountLabel={activeAccountLabel}
        backendOnline={backendOnline}
        privacyMode={privacyMode}
        envPrivacyForced={envPrivacyForced}
        onTogglePrivacy={setPrivacyMode}
        onNewAudit={handleReset}
      />

      <main
        aria-label="Credit100 — Statutory Credit Dispute Auditor"
        className="mx-auto max-w-[1440px] space-y-5 px-6 py-5"
      >
        {error && (
          <div
            role="alert"
            className="flex items-center justify-between gap-4 rounded-md border border-rose-300 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-900"
          >
            <span>{error}</span>
            {backendOnline === false && (
              <button
                type="button"
                onClick={() => void loadHealthAndSamples()}
                className="shrink-0 rounded-md border border-rose-400 bg-card px-3 py-1 text-xs font-semibold text-rose-900 hover:bg-rose-100"
              >
                Retry Connection
              </button>
            )}
          </div>
        )}

        {hasActiveRun && runState.days_elapsed !== undefined && (
          <PenaltyTicker
            daysElapsed={runState.days_elapsed}
            overdueDays={runState.overdue_days ?? 0}
            penaltyInr={runState.penalty_inr ?? 0}
            disputeDate={runState.dispute_opened_date}
            refDate={runState.ref_date}
            stage={runState.stage}
            ioGateStatus={runState.io_gate_status}
            ioReviewed={runState.io_reviewed}
          />
        )}

        <div className="flex flex-col gap-5 lg:flex-row lg:items-start">
          <div className="min-w-0 flex-1 space-y-5">
            {!hasActiveRun ? (
              <OnboardingBar
                samples={samples}
                loadingSamples={loadingSamples}
                isSubmitting={isSubmitting}
                onRunSample={handleRunSample}
                onSubmitUpload={handleSubmitUpload}
              />
            ) : (
              <>
                <BureauMatrix bureaus={runState.bureau_matrix ?? []} />
                <DiffCanvas
                  discrepancies={runState.discrepancies ?? []}
                  tradelines={runState.report_tradelines ?? []}
                  nocRecords={runState.noc_records ?? []}
                />
                {runState.dossier_md && runId && (
                  <DossierPanel
                    runId={runId}
                    caseId={runState.case_id ?? activeCaseId ?? "credit100"}
                    stage={runState.stage}
                    dossierMd={runState.dossier_md}
                    rtiAnnexureMd={runState.rti_annexure_md}
                    citations={runState.citations ?? []}
                    penaltyInr={runState.penalty_inr ?? 0}
                    consequentialLossInr={runState.consequential_loss_inr ?? 0}
                    totalClaimInr={runState.total_claim_inr ?? 0}
                    disputeDate={runState.dispute_opened_date}
                    daysElapsed={runState.days_elapsed}
                    overdueDays={runState.overdue_days}
                    ioGateStatus={runState.io_gate_status}
                    discrepancies={runState.discrepancies}
                    resolvedContacts={runState.resolved_contacts}
                  />
                )}
              </>
            )}
          </div>

          <TracePanel
            events={events}
            waitingForApproval={waitingApproval}
            onOpenApproval={() => setModalOpen(true)}
          />
        </div>
      </main>

      <ApprovalModal
        open={modalOpen}
        penaltyInr={runState.penalty_inr ?? 0}
        overdueDays={runState.overdue_days ?? 0}
        ioGateStatus={runState.io_gate_status ?? ""}
        ioReviewed={Boolean(runState.io_reviewed)}
        submitting={isSubmitting}
        onClose={() => setModalOpen(false)}
        onConfirm={handleConfirmApproval}
      />
    </div>
  );
}
