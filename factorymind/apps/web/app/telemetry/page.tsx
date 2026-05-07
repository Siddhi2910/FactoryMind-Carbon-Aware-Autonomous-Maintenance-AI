"use client";

import { useQuery } from "@tanstack/react-query";
import React, { useMemo, useState } from "react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { apiFetch } from "@/lib/api";
import { useRealtimeStore } from "@/stores/realtime";

type Asset = { id: string; name: string };
type TelemetryPoint = { ts: string; vibration_rms: number; temperature_c: number; load_factor: number };

export default function TelemetryPage() {
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => apiFetch<Asset[]>("/assets") });
  const [assetId, setAssetId] = useState<string>("");
  const recent = useQuery({
    queryKey: ["telemetry-recent", assetId],
    queryFn: () => apiFetch<TelemetryPoint[]>(`/telemetry/recent?asset_id=${assetId}`),
    enabled: !!assetId,
    refetchInterval: 2000
  });
  const events = useRealtimeStore((s) => s.events);

  const live = useMemo(() => {
    const rows = events
      .filter((e) => e.topic === "telemetry.analyzed" && e.asset_id === assetId)
      .slice(0, 40)
      .map((e) => {
        const d: any = e.data ?? {};
        const sh = d.shadow?.latest_telemetry ?? {};
        return {
          ts: e.ts,
          vibration_rms: sh.vibration_rms ?? 0,
          temperature_c: sh.temperature_c ?? 0,
          load_factor: sh.load_factor ?? 0
        };
      })
      .reverse();
    return rows;
  }, [events, assetId]);

  const merged = useMemo(() => {
    const base = recent.data ?? [];
    if (live.length === 0) return base;
    return [...base.slice(-160), ...live].slice(-200);
  }, [recent.data, live]);

  return (
    <div className="grid gap-4">
      <h1 className="text-xl font-semibold">Live telemetry</h1>
      <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="text-sm font-medium">Asset</div>
          <select
            className="rounded-md border border-[hsl(var(--border))] bg-transparent px-3 py-2 text-sm"
            value={assetId}
            onChange={(e) => setAssetId(e.target.value)}
          >
            <option value="">Select…</option>
            {(assets.data ?? []).map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
          <div className="text-xs text-[hsl(var(--muted-foreground))]">
            Chart updates from REST history + websocket analyzed stream.
          </div>
        </div>

        {assetId ? (
          <div className="mt-4 grid md:grid-cols-2 gap-4">
            <Chart title="Vibration (RMS)" data={merged} dataKey="vibration_rms" />
            <Chart title="Temperature (°C)" data={merged} dataKey="temperature_c" />
          </div>
        ) : (
          <div className="mt-4 text-sm text-[hsl(var(--muted-foreground))]">Select an asset to view telemetry.</div>
        )}
      </div>
    </div>
  );
}

function Chart({ title, data, dataKey }: { title: string; data: any[]; dataKey: string }) {
  return (
    <div className="rounded-lg border border-[hsl(var(--border))] bg-black/10 p-3">
      <div className="text-sm font-medium">{title}</div>
      <div className="h-56 mt-2">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data}>
            <XAxis dataKey="ts" hide />
            <YAxis width={36} tick={{ fill: "rgba(255,255,255,0.65)", fontSize: 10 }} />
            <Tooltip contentStyle={{ background: "#0b1220", border: "1px solid rgba(255,255,255,0.1)" }} />
            <Line type="monotone" dataKey={dataKey} stroke="hsl(var(--primary))" dot={false} strokeWidth={2} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

