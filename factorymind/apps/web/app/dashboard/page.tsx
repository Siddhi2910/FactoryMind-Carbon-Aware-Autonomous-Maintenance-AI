"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import React, { useMemo } from "react";

import { apiFetch } from "@/lib/api";
import { useRealtimeStore } from "@/stores/realtime";

type Plant = { id: string; name: string; location: string; grid_region: string };
type Asset = { id: string; plant_id: string; name: string; asset_type: string; criticality: number };

export default function DashboardPage() {
  const plants = useQuery({ queryKey: ["plants"], queryFn: () => apiFetch<Plant[]>("/org/plants") });
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => apiFetch<Asset[]>("/assets") });
  const workorders = useQuery({ queryKey: ["workorders"], queryFn: () => apiFetch<any[]>("/workorders") });
  const results = useQuery({ queryKey: ["decision-results"], queryFn: () => apiFetch<any[]>("/decisions/results") });
  const events = useRealtimeStore((s) => s.events);

  const kpis = useMemo(() => {
    const anomalyEvents = events.filter((e) => e.topic === "anomaly.events");
    const decisionEvents = events.filter((e) => e.topic === "decision.results");
    const woEvents = events.filter((e) => e.topic === "workorders.created");
    return {
      activeAnomalies: anomalyEvents.slice(0, 25).length,
      decisions: decisionEvents.slice(0, 25).length,
      workorders: woEvents.slice(0, 25).length
    };
  }, [events]);

  return (
    <div className="grid gap-6">
      <div className="grid md:grid-cols-4 gap-4">
        <Kpi title="Active anomalies" value={kpis.activeAnomalies} hint="Live from anomaly.events" />
        <Kpi title="Decisions generated" value={results.data?.length ?? 0} hint="From decision results ledger" />
        <Kpi title="Work orders" value={workorders.data?.length ?? 0} hint="Drafts + dispatched" />
        <Kpi title="Plants" value={plants.data?.length ?? 0} hint="Multi-plant / multi-tenant" />
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="Realtime event stream" subtitle="Kafka → API Gateway → WebSocket">
          <div className="text-xs text-[hsl(var(--muted-foreground))]">Latest 12 events</div>
          <div className="mt-2 grid gap-2">
            {events.slice(0, 12).map((e, idx) => (
              <div key={idx} className="text-xs rounded-md border border-[hsl(var(--border))] bg-black/10 p-2">
                <div className="flex items-center justify-between">
                  <span className="font-mono">{e.topic}</span>
                  <span className="text-[hsl(var(--muted-foreground))]">{new Date(e.ts).toLocaleTimeString()}</span>
                </div>
                <div className="text-[hsl(var(--muted-foreground))]">{e.event_type}</div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Demo scenario" subtitle="CNC spindle degradation + negotiation">
          <ol className="text-sm text-[hsl(var(--muted-foreground))] list-decimal pl-5 space-y-2">
            <li>Telemetry simulator emits rising vibration + temperature for CNC Spindle Motor #3.</li>
            <li>Sentinel detects anomaly; hybrid risk increases; anomaly.events fire.</li>
            <li>Agents negotiate tradeoffs and produce a carbon-aware recommendation.</li>
            <li>Integration layer drafts a work order with webhook-ready payload.</li>
            <li>Compliance report is generated for audit-ready workflows.</li>
          </ol>
          <div className="mt-4 flex gap-2 flex-wrap">
            <Link className="text-xs rounded-md border border-[hsl(var(--border))] px-3 py-1 hover:bg-white/5" href="/assets">
              View assets
            </Link>
            <Link className="text-xs rounded-md border border-[hsl(var(--border))] px-3 py-1 hover:bg-white/5" href="/decisions">
              Decision center
            </Link>
            <Link className="text-xs rounded-md border border-[hsl(var(--border))] px-3 py-1 hover:bg-white/5" href="/reports">
              Reports
            </Link>
          </div>
        </Panel>

        <Panel title="Assets" subtitle="Navigate into carbon shadow state">
          <div className="grid gap-2">
            {(assets.data ?? []).slice(0, 6).map((a) => (
              <Link
                key={a.id}
                href={`/assets?focus=${a.id}`}
                className="rounded-md border border-[hsl(var(--border))] bg-black/10 p-3 hover:bg-white/5"
              >
                <div className="flex items-center justify-between">
                  <div className="text-sm font-medium">{a.name}</div>
                  <div className="text-xs text-[hsl(var(--muted-foreground))]">C{a.criticality}</div>
                </div>
                <div className="text-xs text-[hsl(var(--muted-foreground))]">{a.asset_type}</div>
              </Link>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}

function Kpi({ title, value, hint }: { title: string; value: number; hint: string }) {
  return (
    <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
      <div className="text-xs text-[hsl(var(--muted-foreground))]">{title}</div>
      <div className="text-2xl font-semibold mt-1">{value}</div>
      <div className="text-xs text-[hsl(var(--muted-foreground))] mt-2">{hint}</div>
    </div>
  );
}

function Panel({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
      <div className="text-sm font-semibold">{title}</div>
      <div className="text-xs text-[hsl(var(--muted-foreground))] mt-1">{subtitle}</div>
      <div className="mt-4">{children}</div>
    </div>
  );
}

