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
import { api, apiForm, postJson, type Envelope } from "@/lib/api";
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
  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const sessionRef = useRef(0);
  const eventCountRef = useRef(0);
  const submittingRef = useRef(false);

  const clearTimers = useCallback(() => {
    stopStreamRef.current?.();
    stopStreamRef.current = null;
    if (pollTimerRef.current) {
      clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  }, []);

  const loadHealthAndSamples = useCallback(async (signal?: AbortSignal) => {
    try {
      const [health, sampleList] = await Promise.all([
        api<HealthStatus>("/health", { signal }),
        api<SampleCase[]>("/api/samples", { signal }),
      ]);
      if (signal?.aborted) return;
      setBackendOnline(health.status === "up");
      setEnvPrivacyForced(health.privacy_mode);
      setSamples(sampleList);
      setError(null);
    } catch (e) {
      if (signal?.aborted) return;
      setBackendOnline(false);
      setError(
        e instanceof Error
          ? `Backend API unreachable (${e.message}). Start the FastAPI server and retry.`
          : "Backend API unreachable.",
      );
    } finally {
      if (!signal?.aborted) setLoadingSamples(false);
    }
  }, []);

  const invalidateRun = useCallback(() => {
    sessionRef.current++;
    clearTimers();
  }, [clearTimers]);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.resolve().then(() => {
      if (!controller.signal.aborted) void loadHealthAndSamples(controller.signal);
    });
    return () => {
      controller.abort();
      invalidateRun();
    };
  }, [invalidateRun, loadHealthAndSamples]);

  function setSubmitting(value: boolean) {
    submittingRef.current = value;
    setIsSubmitting(value);
  }

  function pollRun(id: string, session: number) {
    if (session !== sessionRef.current) return;
    const poll = async () => {
      try {
        const snap = await api<RunSnapshot>(`/api/runs/${id}`);
        if (session !== sessionRef.current) return;
        eventCountRef.current = snap.events.length;
        setEvents(snap.events);
        setRunState(snap.state);
        const last = snap.events.at(-1);
        if (snap.interrupted || snap.state.result || last?.status === "error") {
          setWaitingApproval(snap.interrupted);
          setModalOpen(snap.interrupted);
          setSubmitting(false);
          if (last?.status === "error") setError(last.error ?? "Audit run failed.");
          return;
        }
        pollTimerRef.current = setTimeout(() => void poll(), 500);
      } catch (e) {
        if (session !== sessionRef.current) return;
        setError(e instanceof Error ? e.message : String(e));
        setSubmitting(false);
      }
    };
    clearTimers();
    void poll();
  }

  function listenToRun(id: string, session: number) {
    clearTimers();
    stopStreamRef.current = streamEvents(`/api/runs/${id}/events?cursor=${eventCountRef.current}`, {
      onMessage: (raw) => {
        if (session !== sessionRef.current) return;
        const { data: event } = JSON.parse(raw) as Envelope<TraceEvent>;
        if (!event) return;
        eventCountRef.current++;
        setEvents((previous) => [...previous, event]);
        if (event.node === "graph" && ["interrupted", "finished", "error"].includes(event.status)) {
          pollRun(id, session);
        }
      },
      onEnd: () => pollRun(id, session),
      onError: () => pollRun(id, session),
    });
  }

  const effectivePrivacy = privacyMode || envPrivacyForced;

  async function startRun(
    submit: () => Promise<{ run_id: string; case_id: string }>,
    accountLabel: string,
  ) {
    if (submittingRef.current) return;
    const session = ++sessionRef.current;
    setError(null);
    setSubmitting(true);
    try {
      const result = await submit();
      if (session !== sessionRef.current) return;
      setActiveCaseId(result.case_id);
      setActiveAccountLabel(accountLabel);
      setRunId(result.run_id);
      listenToRun(result.run_id, session);
    } catch (e) {
      if (session !== sessionRef.current) return;
      setError(e instanceof Error ? e.message : String(e));
      setSubmitting(false);
    }
  }

  function handleRunSample(sample: SampleCase) {
    return startRun(
      () => api("/api/runs", postJson({ sample_id: sample.id, privacy_mode: effectivePrivacy })),
      `${sample.lender} ${sample.account_mask}`,
    );
  }

  function handleSubmitUpload(payload: {
    reportPdf: File;
    nocPdf: File;
    disputeDate: string;
    ioReviewed: boolean;
  }) {
    const form = new FormData();
    form.append("report_pdf", payload.reportPdf);
    form.append("noc_pdf", payload.nocPdf);
    form.append("dispute_date", payload.disputeDate);
    form.append("io_reviewed", String(payload.ioReviewed));
    form.append("privacy_mode", String(effectivePrivacy));
    return startRun(() => apiForm("/api/runs", form), "Uploaded documents");
  }

  async function handleConfirmApproval(payload: {
    consequentialLossInr: number;
    lossNote: string;
  }) {
    if (!runId || submittingRef.current) return;
    const session = sessionRef.current;
    setError(null);
    setSubmitting(true);
    try {
      await api(
        `/api/runs/${runId}/resume`,
        postJson({
          approve: true,
          consequential_loss_inr: payload.consequentialLossInr,
          loss_note: payload.lossNote,
        }),
      );
      if (session !== sessionRef.current) return;
      setModalOpen(false);
      setWaitingApproval(false);
      listenToRun(runId, session);
    } catch (e) {
      if (session !== sessionRef.current) return;
      setError(e instanceof Error ? e.message : String(e));
      setModalOpen(false);
      setSubmitting(false);
    }
  }

  const closeApproval = useCallback(() => setModalOpen(false), []);

  function handleReset() {
    invalidateRun();
    eventCountRef.current = 0;
    setRunId(null);
    setActiveCaseId(null);
    setActiveAccountLabel(null);
    setEvents([]);
    setRunState({});
    setWaitingApproval(false);
    setModalOpen(false);
    setSubmitting(false);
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
        privacyLocked={isSubmitting || hasActiveRun}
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
            isAdmissible={runState.admissible_for_rbios}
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
                />
                {runState.dossier_md && runId && (
                  <DossierPanel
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
        key={runId}
        open={modalOpen}
        penaltyInr={runState.penalty_inr ?? 0}
        overdueDays={runState.overdue_days ?? 0}
        ioGateStatus={runState.io_gate_status ?? ""}
        ioReviewed={Boolean(runState.io_reviewed)}
        submitting={isSubmitting}
        onClose={closeApproval}
        onConfirm={handleConfirmApproval}
      />
    </div>
  );
}
