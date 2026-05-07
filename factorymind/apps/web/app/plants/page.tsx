"use client";

import { useQuery } from "@tanstack/react-query";
import React from "react";

import { apiFetch } from "@/lib/api";

type Plant = { id: string; name: string; location: string; grid_region: string };

export default function PlantsPage() {
  const plants = useQuery({ queryKey: ["plants"], queryFn: () => apiFetch<Plant[]>("/org/plants") });
  return (
    <div className="grid gap-4">
      <h1 className="text-xl font-semibold">Plant view</h1>
      <div className="grid md:grid-cols-2 gap-3">
        {(plants.data ?? []).map((p) => (
          <div key={p.id} className="rounded-xl border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
            <div className="text-sm font-medium">{p.name}</div>
            <div className="text-xs text-[hsl(var(--muted-foreground))] mt-1">{p.location}</div>
            <div className="text-xs text-[hsl(var(--muted-foreground))] mt-2">Grid region: {p.grid_region}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

