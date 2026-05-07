"use client";

import React, { useMemo } from "react";

import { useRealtimeStore } from "@/stores/realtime";

export default function AgentsPage() {
  const events = useRealtimeStore((s) => s.events);
  const decisionEvents = useMemo(() => events.filter((e) => e.topic === "decision.results").slice(0, 20), [events]);
  const complianceEvents = useMemo(() => events.filter((e) => e.topic === "compliance.events").slice(0, 20), [events]);

  return (
    <div className="grid gap-4">
      <h1 className="text-xl font-semibold">Agent negotiation trace</h1>
      <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
        <div className="text-sm font-semibold">Decision stream</div>
        <div className="mt-3 grid gap-2">
          {decisionEvents.map((e, idx) => (
            <TraceCard key={idx} title={e.event_type} subtitle={e.ts} body={JSON.stringify(getEventBody(e.data), null, 2)} />
          ))}
        </div>
      </div>

      <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
        <div className="text-sm font-semibold">Compliance events</div>
        <div className="mt-3 grid gap-2">
          {complianceEvents.map((e, idx) => (
            <TraceCard key={idx} title={e.event_type} subtitle={e.ts} body={JSON.stringify(e.data, null, 2)} />
          ))}
        </div>
      </div>
    </div>
  );
}

function TraceCard({ title, subtitle, body }: { title: string; subtitle: string; body: string }) {
  return (
    <div className="rounded-md border border-[hsl(var(--border))] bg-black/10 p-3">
      <div className="flex items-center justify-between">
        <div className="text-sm font-medium">{title}</div>
        <div className="text-xs text-[hsl(var(--muted-foreground))]">{new Date(subtitle).toLocaleTimeString()}</div>
      </div>
      <pre className="mt-2 text-xs text-[hsl(var(--muted-foreground))] overflow-auto whitespace-pre-wrap">{body}</pre>
    </div>
  );
}

function getEventBody(data: unknown): unknown {
  if (!data || typeof data !== "object") return data;
  const record = data as Record<string, unknown>;
  return record.rationale ?? record;
}

