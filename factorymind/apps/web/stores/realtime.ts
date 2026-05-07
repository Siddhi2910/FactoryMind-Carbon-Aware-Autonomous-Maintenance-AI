"use client";

import { create } from "zustand";

export type RealtimeEvent = {
  topic: string;
  event_type: string;
  ts: string;
  tenant_id: string;
  plant_id?: string | null;
  asset_id?: string | null;
  correlation_id?: string | null;
  data?: unknown;
};

type RealtimeState = {
  connected: boolean;
  events: RealtimeEvent[];
  setConnected: (v: boolean) => void;
  pushEvent: (e: RealtimeEvent) => void;
  clear: () => void;
};

export const useRealtimeStore = create<RealtimeState>((set) => ({
  connected: false,
  events: [],
  setConnected: (v) => set({ connected: v }),
  pushEvent: (e) =>
    set((s) => ({
      events: [e, ...s.events].slice(0, 250)
    })),
  clear: () => set({ events: [] })
}));

