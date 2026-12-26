"use client";

export type TraceEvent = {
  node: string;
  status: string;
  tier_used: string | null;
  ms: number;
  tool?: string;
  error?: string;
};

const tierColor: Record<string, string> = {
  groq: "bg-amber-100 text-amber-900",
  gemini: "bg-teal-100 text-teal-900",
  local: "bg-emerald-100 text-emerald-900",
};

export default function TracePanel({ events }: { events: TraceEvent[] }) {
  return (
    <aside
      aria-labelledby="trace-title"
      className="w-full shrink-0 rounded-lg border border-border bg-card p-4 text-sm md:w-80"
    >
      <h2 id="trace-title" className="mb-2 font-semibold text-foreground">
        Agent trace
      </h2>
      {events.length === 0 && <p className="text-muted-foreground">No audit run started.</p>}
      <ol aria-live="polite" aria-relevant="additions" className="space-y-1.5 font-mono text-xs">
        {events.map((e, i) => (
          <li key={i} className="flex items-center gap-2">
            <span className="w-20 truncate font-medium">{e.node}</span>
            <span className={e.status === "error" ? "text-destructive" : "text-muted-foreground"}>
              {e.status}
            </span>
            {e.tool && <span className="text-teal-800">{e.tool}</span>}
            {e.tier_used && (
              <span className={`rounded px-1.5 py-0.5 ${tierColor[e.tier_used] ?? "bg-muted"}`}>
                {e.tier_used}
              </span>
            )}
            {e.ms > 0 && (
              <span className="ml-auto tabular-nums text-muted-foreground">{e.ms} ms</span>
            )}
            {e.error && <span className="sr-only">: {e.error}</span>}
          </li>
        ))}
      </ol>
    </aside>
  );
}
