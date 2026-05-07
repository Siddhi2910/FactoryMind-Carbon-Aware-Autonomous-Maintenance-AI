"use client";

import { WS_BASE } from "@/lib/env";
import { useAuthStore } from "@/stores/auth";
import { useRealtimeStore, type RealtimeEvent } from "@/stores/realtime";

let ws: WebSocket | null = null;

export function connectRealtime() {
  const token = useAuthStore.getState().token;
  if (!token) return;
  if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;

  ws = new WebSocket(`${WS_BASE.replace(/^http/, "ws")}/ws?token=${encodeURIComponent(token)}`);
  useRealtimeStore.getState().setConnected(false);

  ws.onopen = () => useRealtimeStore.getState().setConnected(true);
  ws.onclose = () => useRealtimeStore.getState().setConnected(false);
  ws.onerror = () => useRealtimeStore.getState().setConnected(false);
  ws.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data) as RealtimeEvent;
      useRealtimeStore.getState().pushEvent(msg);
    } catch {
      // ignore
    }
  };
}

export function disconnectRealtime() {
  if (ws) {
    ws.close();
    ws = null;
  }
  useRealtimeStore.getState().setConnected(false);
}

