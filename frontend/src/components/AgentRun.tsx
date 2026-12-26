"use client";

import { useRef, useState } from "react";
import TracePanel, { type TraceEvent } from "@/components/TracePanel";
import { api, postJson } from "@/lib/api";
import { streamEvents } from "@/lib/sse";

/** Runs the statutory credit-dispute agent on `input` with live SSE trace and approval gate. */
export default function AgentRun({ input }: { input: string }) {
  const [privacy, setPrivacy] = useState(false);
  const [events, setEvents] = useState<TraceEvent[]>([]);
  const [runId, setRunId] = useState<string | null>(null);
  const [waiting, setWaiting] = useState(false);
  const [result, setResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const stop = useRef<(() => void) | null>(null);

  async function guarded(fn: () => Promise<void>) {
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  function listen(id: string) {
    stop.current?.();
    stop.current = streamEvents(`/api/runs/${id}/events`, {
      onMessage: (data) => {
        const ev: TraceEvent & { result?: string } = JSON.parse(data);
        setEvents((prev) => [...prev, ev]);
        if (ev.node === "human_loss_gate" && ev.status === "waiting") setWaiting(true);
        if (ev.result) setResult(ev.result);
      },
      onEnd: () => {
        stop.current = null;
      },
      onError: (e) => setError(e.message),
    });
  }

  const run = () =>
    guarded(async () => {
      setEvents([]);
      setResult(null);
      setWaiting(false);
      const { run_id } = await api<{ run_id: string }>(
        "/api/runs",
        postJson({
          report_text: input,
          noc_text: "HDFC Bank NOC Closed ₹0",
          dispute_date: new Date(Date.now() - 47 * 86400_000).toISOString().slice(0, 10),
          io_reviewed: true,
          privacy_mode: privacy,
        }),
      );
      setRunId(run_id);
      listen(run_id);
    });

  const decide = (approve: boolean) =>
    guarded(async () => {
      setWaiting(false);
      await api<{ run_id: string }>(
        `/api/runs/${runId}/resume`,
        postJson({ approve, consequential_loss_inr: 125000, loss_note: "Approved in audit" }),
      );
    });

  return (
    <div className="flex flex-col gap-4 md:flex-row">
      <div className="flex-1 space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 disabled:opacity-40"
            onClick={run}
            disabled={!input.trim()}
          >
            Run audit
          </button>
          <label className="flex items-center gap-2 text-sm text-foreground">
            <input
              type="checkbox"
              checked={privacy}
              onChange={(e) => setPrivacy(e.target.checked)}
            />
            Privacy Mode (local GPU only)
          </label>
        </div>
        {error && (
          <p
            role="alert"
            className="rounded-md border border-destructive/40 bg-red-50 p-3 text-sm text-red-900"
          >
            {error}
          </p>
        )}
        {waiting && (
          <div
            role="group"
            aria-labelledby="approval-q"
            className="rounded-md border border-amber-400 bg-amber-50 p-4"
          >
            <p id="approval-q" className="mb-2 text-sm font-medium text-amber-950">
              Confirm statutory escalation action before generating final dossier?
            </p>
            <button
              type="button"
              className="mr-2 rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground"
              onClick={() => decide(true)}
            >
              Approve
            </button>
            <button
              type="button"
              className="rounded-md border border-border bg-card px-3 py-1.5 text-sm font-medium text-foreground"
              onClick={() => decide(false)}
            >
              Reject
            </button>
          </div>
        )}
        <div role="status" aria-live="polite">
          {result && (
            <p className="rounded-md border border-border bg-card p-3 text-sm font-medium text-foreground">
              Result: {result}
            </p>
          )}
        </div>
      </div>
      <TracePanel events={events} />
    </div>
  );
}
