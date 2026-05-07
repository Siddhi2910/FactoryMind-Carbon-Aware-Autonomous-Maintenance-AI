"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import React, { useMemo, useState } from "react";

import { apiFetch } from "@/lib/api";
import { useAuthStore } from "@/stores/auth";

type Tenant = { id: string; name: string; slug: string };

export default function LoginPage() {
  const router = useRouter();
  const { setToken, tenantSlug, setTenantSlug } = useAuthStore();
  const [email, setEmail] = useState("maint@acme.example");
  const [password, setPassword] = useState("demo1234");

  const tenants = useQuery({
    queryKey: ["tenants"],
    queryFn: () => apiFetch<Tenant[]>("/org/tenants")
  });

  const selected = useMemo(() => {
    const list = tenants.data ?? [];
    if (tenantSlug) return tenantSlug;
    return list[0]?.slug ?? "";
  }, [tenants.data, tenantSlug]);

  const login = useMutation({
    mutationFn: async () => {
      const res = await apiFetch<{ access_token: string }>(`/auth/login`, {
        method: "POST",
        body: JSON.stringify({ tenant_slug: selected, email, password })
      });
      return res.access_token;
    },
    onSuccess: (t) => {
      setTenantSlug(selected);
      setToken(t);
      router.push("/dashboard");
    }
  });

  return (
    <div className="min-h-[70vh] flex items-center justify-center">
      <div className="w-full max-w-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] rounded-xl p-6">
        <div className="text-sm text-[hsl(var(--muted-foreground))]">Enterprise demo login</div>
        <h1 className="text-2xl font-semibold mt-2">Sign in to FactoryMind</h1>
        <p className="text-sm text-[hsl(var(--muted-foreground))] mt-2">
          Demo user password is <span className="font-mono">demo1234</span>
        </p>

        <div className="mt-6 grid gap-3">
          <label className="text-sm">
            Tenant
            <select
              className="mt-1 w-full rounded-md border border-[hsl(var(--border))] bg-transparent px-3 py-2 text-sm"
              value={selected}
              onChange={(e) => setTenantSlug(e.target.value)}
            >
              {(tenants.data ?? []).map((t) => (
                <option key={t.id} value={t.slug}>
                  {t.name}
                </option>
              ))}
            </select>
          </label>

          <label className="text-sm">
            Email
            <input
              className="mt-1 w-full rounded-md border border-[hsl(var(--border))] bg-transparent px-3 py-2 text-sm"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>

          <label className="text-sm">
            Password
            <input
              type="password"
              className="mt-1 w-full rounded-md border border-[hsl(var(--border))] bg-transparent px-3 py-2 text-sm"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          <button
            className="mt-2 inline-flex items-center justify-center rounded-md bg-[hsl(var(--primary))] px-4 py-2 text-sm font-medium text-[hsl(var(--primary-foreground))]"
            onClick={() => login.mutate()}
            disabled={login.isPending || tenants.isLoading || !selected}
          >
            {login.isPending ? "Signing in..." : "Sign in"}
          </button>

          {login.isError ? (
            <div className="text-sm text-red-300">Login failed. Check tenant/email/password.</div>
          ) : null}
        </div>
      </div>
    </div>
  );
}

