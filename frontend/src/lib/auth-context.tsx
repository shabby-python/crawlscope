"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { apiFetch, ApiError, setToken } from "@/lib/api-client";
import type { TokenResponse, User } from "@/types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

// CrawlScope has no sign-up/sign-in screen: it's built for a single local user
// running their own stack (see docs/known-limitations.md). This account is
// created (once) and signed in automatically on first load. The backend's
// auth/tenant-isolation model is otherwise untouched — this only removes the
// UI gate, not the underlying access control.
// NOTE: must not use a reserved/special-use TLD (.local, .test, .invalid, ...)
// — pydantic's EmailStr rejects those regardless of deliverability checks.
const LOCAL_EMAIL = "local-user@crawlscope.app";
const LOCAL_PASSWORD = "crawlscope-local-user";

async function loginLocalUser(): Promise<User> {
  try {
    const token = await apiFetch<TokenResponse>("/auth/login", {
      method: "POST",
      body: { email: LOCAL_EMAIL, password: LOCAL_PASSWORD },
    });
    setToken(token.access_token);
  } catch (err) {
    if (err instanceof ApiError && err.code === "INVALID_CREDENTIALS") {
      await apiFetch<User>("/auth/register", {
        method: "POST",
        body: { email: LOCAL_EMAIL, password: LOCAL_PASSWORD, full_name: "Local User" },
      });
      const token = await apiFetch<TokenResponse>("/auth/login", {
        method: "POST",
        body: { email: LOCAL_EMAIL, password: LOCAL_PASSWORD },
      });
      setToken(token.access_token);
    } else {
      throw err;
    }
  }
  return apiFetch<User>("/auth/me");
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<User>("/auth/me")
      .then(setUser)
      .catch(() => loginLocalUser().then(setUser))
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  function logout() {
    setToken(null);
    setUser(null);
    setLoading(true);
    loginLocalUser()
      .then(setUser)
      .finally(() => setLoading(false));
  }

  return <AuthContext.Provider value={{ user, loading, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
