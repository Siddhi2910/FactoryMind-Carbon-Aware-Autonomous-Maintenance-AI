"use client";

import { create } from "zustand";

type AuthState = {
  token: string | null;
  tenantSlug: string | null;
  setToken: (t: string | null) => void;
  setTenantSlug: (s: string | null) => void;
  hydrate: () => void;
  logout: () => void;
};

export const useAuthStore = create<AuthState>((set, get) => ({
  token: null,
  tenantSlug: null,
  setToken: (t) => {
    set({ token: t });
    if (typeof window !== "undefined") {
      if (t) localStorage.setItem("fm_token", t);
      else localStorage.removeItem("fm_token");
    }
  },
  setTenantSlug: (s) => {
    set({ tenantSlug: s });
    if (typeof window !== "undefined") {
      if (s) localStorage.setItem("fm_tenant", s);
      else localStorage.removeItem("fm_tenant");
    }
  },
  hydrate: () => {
    if (typeof window === "undefined") return;
    const t = localStorage.getItem("fm_token");
    const s = localStorage.getItem("fm_tenant");
    set({ token: t, tenantSlug: s });
  },
  logout: () => {
    get().setToken(null);
    get().setTenantSlug(null);
  }
}));

