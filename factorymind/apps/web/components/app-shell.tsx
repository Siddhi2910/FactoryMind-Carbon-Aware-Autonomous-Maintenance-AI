"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import React, { useEffect } from "react";

import { connectRealtime, disconnectRealtime } from "@/lib/ws";
import { useAuthStore } from "@/stores/auth";
import { useRealtimeStore } from "@/stores/realtime";

const nav = [
  { href: "/dashboard", label: "Overview" },
  { href: "/plants", label: "Plants" },
  { href: "/assets", label: "Assets" },
  { href: "/telemetry", label: "Live Telemetry" },
  { href: "/decisions", label: "Decision Center" },
  { href: "/agents", label: "Agent Trace" },
  { href: "/workorders", label: "Work Orders" },
  { href: "/reports", label: "Reports" },
  { href: "/settings", label: "Settings" }
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { token, hydrate, logout } = useAuthStore();
  const connected = useRealtimeStore((s) => s.connected);

  useEffect(() => {
    hydrate();
  }, [hydrate]);

  useEffect(() => {
    if (!token) return;
    connectRealtime();
    const t = setInterval(() => connectRealtime(), 5000);
    return () => {
      clearInterval(t);
      disconnectRealtime();
    };
  }, [token]);

  const showNav = pathname !== "/login" && pathname !== "/";
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-[hsl(var(--border))] bg-[hsl(var(--background))]/80 backdrop-blur">
        <div className="mx-auto max-w-7xl px-4 py-3 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Link href="/dashboard" className="font-semibold tracking-tight">
              FactoryMind
            </Link>
            <span className="text-xs text-[hsl(var(--muted-foreground))]">
              Realtime: {connected ? "connected" : "offline"}
            </span>
          </div>
          <div className="flex items-center gap-3">
            {token ? (
              <button
                className="text-sm text-[hsl(var(--muted-foreground))] hover:text-[hsl(var(--foreground))]"
                onClick={() => logout()}
              >
                Logout
              </button>
            ) : (
              <Link href="/login" className="text-sm text-[hsl(var(--muted-foreground))] hover:text-[hsl(var(--foreground))]">
                Login
              </Link>
            )}
          </div>
        </div>
        {showNav ? (
          <nav className="mx-auto max-w-7xl px-4 pb-3 flex gap-2 flex-wrap">
            {nav.map((n) => {
              const active = pathname?.startsWith(n.href);
              return (
                <Link
                  key={n.href}
                  href={n.href}
                  className={`text-xs rounded-md border px-3 py-1 ${
                    active
                      ? "bg-[hsl(var(--muted))] border-[hsl(var(--border))] text-[hsl(var(--foreground))]"
                      : "border-transparent text-[hsl(var(--muted-foreground))] hover:text-[hsl(var(--foreground))] hover:border-[hsl(var(--border))]"
                  }`}
                >
                  {n.label}
                </Link>
              );
            })}
          </nav>
        ) : null}
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
    </div>
  );
}

