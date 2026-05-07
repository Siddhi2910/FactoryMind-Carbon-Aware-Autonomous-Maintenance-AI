"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import React, { useState } from "react";

import { apiFetch } from "@/lib/api";

export default function SettingsPage() {
  const policy = useQuery({ queryKey: ["policy"], queryFn: () => apiFetch<any>("/policies/current") });
  const [mode, setMode] = useState("balanced");
  const [risk, setRisk] = useState(0.4);
  const [carbon, setCarbon] = useState(0.2);
  const [downtime, setDowntime] = useState(0.3);
  const [cost, setCost] = useState(0.1);

  React.useEffect(() => {
    if (!policy.data) return;
    setMode(policy.data.mode);
    setRisk(policy.data.weights?.risk ?? 0.4);
    setCarbon(policy.data.weights?.carbon ?? 0.2);
    setDowntime(policy.data.weights?.downtime ?? 0.3);
    setCost(policy.data.weights?.cost ?? 0.1);
  }, [policy.data]);

  const save = useMutation({
    mutationFn: () =>
      apiFetch("/policies/current", {
        method: "PUT",
        body: JSON.stringify({ mode, weights: { risk, carbon, downtime, cost }, thresholds: policy.data?.thresholds ?? {} })
      }),
    onSuccess: () => policy.refetch()
  });

  return (
    <div className="grid gap-4">
      <h1 className="text-xl font-semibold">Settings / policy tuning</h1>
      <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
        <div className="text-sm font-semibold">Decision optimization policy</div>
        <div className="text-xs text-[hsl(var(--muted-foreground))] mt-1">
          score = weighted combination of risk + carbon + downtime + cost (lower is better)
        </div>

        <div className="mt-4 grid md:grid-cols-2 gap-4">
          <label className="text-sm">
            Policy mode
            <select
              className="mt-1 w-full rounded-md border border-[hsl(var(--border))] bg-transparent px-3 py-2 text-sm"
              value={mode}
              onChange={(e) => setMode(e.target.value)}
            >
              <option value="production_first">Production first</option>
              <option value="balanced">Balanced</option>
              <option value="sustainability_first">Sustainability first</option>
              <option value="safety_critical">Safety critical</option>
            </select>
          </label>

          <div className="grid gap-3">
            <Slider label="Risk weight" value={risk} set={setRisk} />
            <Slider label="Carbon weight" value={carbon} set={setCarbon} />
            <Slider label="Downtime weight" value={downtime} set={setDowntime} />
            <Slider label="Cost weight" value={cost} set={setCost} />
          </div>
        </div>

        <div className="mt-4 flex items-center gap-3">
          <button
            className="rounded-md bg-[hsl(var(--primary))] px-4 py-2 text-sm font-medium text-[hsl(var(--primary-foreground))]"
            onClick={() => save.mutate()}
            disabled={save.isPending}
          >
            {save.isPending ? "Saving…" : "Save"}
          </button>
          <div className="text-xs text-[hsl(var(--muted-foreground))]">
            Applies immediately to future decision requests.
          </div>
        </div>
      </div>
    </div>
  );
}

function Slider({ label, value, set }: { label: string; value: number; set: (v: number) => void }) {
  return (
    <label className="text-sm">
      {label}: <span className="font-mono text-xs">{value.toFixed(2)}</span>
      <input
        type="range"
        min={0}
        max={1}
        step={0.01}
        value={value}
        onChange={(e) => set(parseFloat(e.target.value))}
        className="mt-1 w-full"
      />
    </label>
  );
}

