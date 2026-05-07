"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";

import { apiFetch } from "@/lib/api";

type Asset = { id: string; plant_id: string; name: string; asset_type: string; criticality: number; rated_power_kw: number };

export default function AssetsPage() {
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => apiFetch<Asset[]>("/assets") });
  const [focus, setFocus] = useState<string | null>(null);
  const shadow = useQuery({
    queryKey: ["shadow", focus],
    queryFn: () => apiFetch<any>(`/assets/${focus}/shadow`),
    enabled: !!focus
  });
  const anomaly = useQuery({
    queryKey: ["latest-anomaly", focus],
    queryFn: () => apiFetch<any>(`/assets/${focus}/latest-anomaly`),
    enabled: !!focus
  });

  const list = assets.data ?? [];

  useEffect(() => {
    if (!focus && list.length > 0) {
      setFocus(list[0].id);
    }
  }, [focus, list]);

  const selected = focus ?? list[0]?.id ?? null;

  return (
    <div className="grid gap-4">
      <h1 className="text-xl font-semibold">Asset detail</h1>
      <div className="grid lg:grid-cols-3 gap-4">
        <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
          <div className="text-sm font-semibold">Assets</div>
          <div className="mt-3 grid gap-2">
            {list.map((a) => (
              <button
                key={a.id}
                onClick={() => setFocus(a.id)}
                className={`text-left rounded-md border px-3 py-2 ${
                  selected === a.id ? "border-[hsl(var(--border))] bg-black/10" : "border-transparent hover:border-[hsl(var(--border))] hover:bg-white/5"
                }`}
              >
                <div className="text-sm font-medium">{a.name}</div>
                <div className="text-xs text-[hsl(var(--muted-foreground))]">{a.asset_type} · C{a.criticality}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-2 rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
          <div className="text-sm font-semibold">Digital Carbon Shadow</div>
          <div className="text-xs text-[hsl(var(--muted-foreground))] mt-1">
            Fast decision-state model: latest telemetry, anomaly/risk, carbon context, options, agent discussion, recommendation.
          </div>
          <div className="mt-4 grid md:grid-cols-2 gap-3">
            <Info title="Health class" value={shadow.data?.shadow?.health_class ?? anomaly.data?.health_class ?? "—"} />
            <Info title="Failure risk" value={fmt(shadow.data?.shadow?.failure_risk ?? anomaly.data?.failure_risk)} />
            <Info title="Urgency" value={shadow.data?.shadow?.urgency ?? anomaly.data?.urgency ?? "—"} />
            <Info title="TTA (hours)" value={fmt(shadow.data?.shadow?.tta_hours ?? anomaly.data?.tta_hours)} />
            <Info title="Energy kW est" value={fmt(shadow.data?.shadow?.energy_intensity_kw_est)} />
            <Info title="Recommendation" value={shadow.data?.shadow?.recommendation ?? "—"} />
          </div>

          <div className="mt-5">
            <div className="text-sm font-semibold">Agent discussion summary</div>
            <div className="mt-2 text-sm text-[hsl(var(--muted-foreground))] whitespace-pre-wrap">
              {shadow.data?.shadow?.agent_discussion_summary ?? "Waiting for decisions…"}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function Info({ title, value }: { title: string; value: string }) {
  return (
    <div className="rounded-lg border border-[hsl(var(--border))] bg-black/10 p-3">
      <div className="text-xs text-[hsl(var(--muted-foreground))]">{title}</div>
      <div className="text-sm font-medium mt-1">{value}</div>
    </div>
  );
}

function fmt(v: unknown) {
  if (v === null || v === undefined) return "—";
  if (typeof v === "number") return v.toFixed(2);
  return String(v);
}

