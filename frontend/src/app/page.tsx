"use client";

import { useState } from "react";
import AgentRun from "@/components/AgentRun";
import { api } from "@/lib/api";

type Sample = { id: string; title: string; input: string };

export default function Home() {
  const [input, setInput] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function loadSample() {
    setError(null);
    try {
      const samples = await api<Sample[]>("/api/samples");
      if (samples[0]) setInput(samples[0].input);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <main aria-labelledby="page-title" className="mx-auto max-w-6xl space-y-4 p-6">
      <header className="border-b border-border pb-4">
        <h1 id="page-title" className="text-2xl font-bold tracking-tight text-foreground">
          Credit100 — Statutory Credit Dispute Auditor
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Audit bureau tradelines against bank NOCs, track RBI&apos;s 30-day statutory deadline, and
          prepare RB-IOS 2026 Ombudsman escalations.
        </p>
      </header>
      <div className="space-y-2">
        <label htmlFor="case-input" className="block text-sm font-medium text-foreground">
          Dispute summary and closure evidence
        </label>
        <textarea
          id="case-input"
          className="h-32 w-full rounded-md border border-input bg-card p-3 text-sm text-foreground"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Paste credit tradeline and NOC details, or load a sample case below."
          maxLength={4000}
        />
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          className="rounded-md border border-border bg-card px-3 py-1.5 text-sm font-medium text-foreground hover:bg-accent"
          onClick={loadSample}
        >
          Load sample case
        </button>
      </div>
      {error && (
        <p
          role="alert"
          className="rounded-md border border-destructive/40 bg-red-50 p-3 text-sm text-red-900"
        >
          {error}
        </p>
      )}
      <AgentRun input={input} />
    </main>
  );
}
