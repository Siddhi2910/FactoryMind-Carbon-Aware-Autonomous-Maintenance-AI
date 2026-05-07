"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import React from "react";

import { apiFetch } from "@/lib/api";

export default function WorkOrdersPage() {
  const workorders = useQuery({ queryKey: ["workorders"], queryFn: () => apiFetch<any[]>("/workorders"), refetchInterval: 4000 });
  const dispatch = useMutation({
    mutationFn: (id: string) => apiFetch(`/workorders/${id}/dispatch`, { method: "POST" }),
    onSuccess: () => workorders.refetch()
  });

  return (
    <div className="grid gap-4">
      <h1 className="text-xl font-semibold">Work order queue</h1>
      <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
        <div className="text-sm font-semibold">Drafts & dispatch</div>
        <div className="mt-3 grid gap-2">
          {(workorders.data ?? []).map((w) => (
            <div key={w.id} className="rounded-md border border-[hsl(var(--border))] bg-black/10 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-sm font-medium">{w.summary}</div>
                <div className="flex items-center gap-2">
                  <span className="text-xs text-[hsl(var(--muted-foreground))]">{w.status}</span>
                  {w.status !== "dispatched" ? (
                    <button
                      className="text-xs rounded-md border border-[hsl(var(--border))] px-3 py-1 hover:bg-white/5"
                      onClick={() => dispatch.mutate(w.id)}
                      disabled={dispatch.isPending}
                    >
                      Dispatch
                    </button>
                  ) : null}
                </div>
              </div>
              <div className="text-xs text-[hsl(var(--muted-foreground))] mt-1">{new Date(w.created_at).toLocaleString()}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

