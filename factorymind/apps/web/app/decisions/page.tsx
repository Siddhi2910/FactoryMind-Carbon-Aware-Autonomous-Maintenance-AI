"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import React, { useMemo, useState } from "react";

import { apiFetch } from "@/lib/api";

type Asset = { id: string; name: string };

export default function DecisionsPage() {
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => apiFetch<Asset[]>("/assets") });
  const results = useQuery({ queryKey: ["decision-results"], queryFn: () => apiFetch<any[]>("/decisions/results"), refetchInterval: 4000 });
  const [assetId, setAssetId] = useState<string>("");

  const trigger = useMutation({
    mutationFn: () => apiFetch(`/decisions/trigger`, { method: "POST", body: JSON.stringify({ asset_id: assetId, policy_mode: "balanced" }) }),
    onSuccess: () => results.refetch()
  });

  const approve = useMutation({
    mutationFn: (id: string) => apiFetch(`/decisions/results/${id}/approve`, { method: "POST" }),
    onSuccess: () => results.refetch()
  });

  const sorted = useMemo(() => (results.data ?? []).slice(0, 50), [results.data]);

  return (
    <div className="grid gap-4">
      <h1 className="text-xl font-semibold">Decision center</h1>

      <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
        <div className="text-sm font-semibold">Trigger decision (manual)</div>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <select
            className="rounded-md border border-[hsl(var(--border))] bg-transparent px-3 py-2 text-sm"
            value={assetId}
            onChange={(e) => setAssetId(e.target.value)}
          >
            <option value="">Select asset…</option>
            {(assets.data ?? []).map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
          <button
            className="rounded-md bg-[hsl(var(--primary))] px-4 py-2 text-sm font-medium text-[hsl(var(--primary-foreground))]"
            disabled={!assetId || trigger.isPending}
            onClick={() => trigger.mutate()}
          >
            {trigger.isPending ? "Queuing…" : "Request decision"}
          </button>
          <div className="text-xs text-[hsl(var(--muted-foreground))]">
            Auto-trigger also happens from anomaly.events when risk is high.
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
        <div className="text-sm font-semibold">Decision results</div>
        <div className="mt-3 grid gap-2">
          {sorted.map((r) => (
            <div key={r.id} className="rounded-md border border-[hsl(var(--border))] bg-black/10 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-sm font-medium">
                  {r.recommended_option_key}{" "}
                  <span className="text-xs text-[hsl(var(--muted-foreground))]">({(r.confidence ?? 0).toFixed(2)})</span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-[hsl(var(--muted-foreground))]">
                    {r.approved_at ? "Approved" : r.requires_human_approval ? "Pending approval" : "Auto-approved"}
                  </span>
                  {!r.approved_at ? (
                    <button
                      className="text-xs rounded-md border border-[hsl(var(--border))] px-3 py-1 hover:bg-white/5"
                      onClick={() => approve.mutate(r.id)}
                      disabled={approve.isPending}
                    >
                      Approve
                    </button>
                  ) : null}
                </div>
              </div>
              <div className="mt-2 text-xs text-[hsl(var(--muted-foreground))] whitespace-pre-wrap">{r.rationale}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

