"use client";

import { useQuery } from "@tanstack/react-query";
import React, { useState } from "react";

import { apiFetch } from "@/lib/api";

export default function ReportsPage() {
  const reports = useQuery({ queryKey: ["reports"], queryFn: () => apiFetch<any[]>("/reports/compliance"), refetchInterval: 5000 });
  const [focus, setFocus] = useState<string | null>(null);
  const report = useQuery({
    queryKey: ["report", focus],
    queryFn: () => apiFetch<any>(`/reports/compliance/${focus}`),
    enabled: !!focus
  });

  return (
    <div className="grid gap-4">
      <h1 className="text-xl font-semibold">Reports & exports</h1>
      <div className="grid lg:grid-cols-3 gap-4">
        <div className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
          <div className="text-sm font-semibold">Compliance reports</div>
          <div className="mt-3 grid gap-2">
            {(reports.data ?? []).map((r) => (
              <button
                key={r.id}
                className={`text-left rounded-md border px-3 py-2 ${
                  focus === r.decision_result_id ? "border-[hsl(var(--border))] bg-black/10" : "border-transparent hover:border-[hsl(var(--border))] hover:bg-white/5"
                }`}
                onClick={() => setFocus(r.decision_result_id)}
              >
                <div className="text-sm font-medium">{r.title}</div>
                <div className="text-xs text-[hsl(var(--muted-foreground))]">{new Date(r.created_at).toLocaleString()}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-2 rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
          <div className="flex items-center justify-between gap-3">
            <div>
              <div className="text-sm font-semibold">Report viewer</div>
              <div className="text-xs text-[hsl(var(--muted-foreground))]">Audit-ready carbon decision report aligned for compliance workflows</div>
            </div>
            {focus ? (
              <a
                className="text-xs rounded-md border border-[hsl(var(--border))] px-3 py-1 hover:bg-white/5"
                href={`http://localhost:8006/reports/${focus}.pdf`}
                target="_blank"
              >
                PDF export
              </a>
            ) : null}
          </div>

          <div className="mt-4">
            {report.data ? (
              <pre className="text-xs text-[hsl(var(--muted-foreground))] whitespace-pre-wrap overflow-auto max-h-[65vh] bg-black/10 border border-[hsl(var(--border))] rounded-md p-3">
                {report.data.content_markdown}
              </pre>
            ) : (
              <div className="text-sm text-[hsl(var(--muted-foreground))]">Select a report to view.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

