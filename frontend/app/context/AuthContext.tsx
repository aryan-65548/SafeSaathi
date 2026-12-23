"use client";
import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from "react";
import { useRouter, usePathname } from "next/navigation";

interface User {
  sub: string; // User ID
  email: string;
  name?: string;
  angel_name?: string;
  angel_phone?: string;
  role: string;
  exp: number;
}

interface AuthContextType {
  user: User | null;
  accessToken: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string) => Promise<void>;
  logout: () => void;
  updateAccessToken: (token: string) => Promise<void>;
  apiFetch: (url: string, options?: RequestInit) => Promise<Response>;
}

const AuthContext = createContext<AuthContextType | null>(null);

const GATEWAY_API = process.env.NEXT_PUBLIC_GATEWAY_API || "http://localhost:8002";

function decodeJwt(token: string): any {
  try {
    const base64Url = token.split(".")[1];
    const base64 = base64Url.replace(/-/g, "+").replace(/_/g, "/");
    const jsonPayload = decodeURIComponent(
      atob(base64)
        .split("")
        .map((c) => "%" + ("00" + c.charCodeAt(0).toString(16)).slice(-2))
        .join("")
    );
    return JSON.parse(jsonPayload);
  } catch (e) {
    return null;
  }
}

// The guardian's details are kept on this device only, so SOS works offline
const GUARDIAN_KEY = "guardian";

function userFromToken(token: string): User | null {
  const decoded: User | null = decodeJwt(token);
  if (!decoded) return null;
  try {
    const guardian = JSON.parse(localStorage.getItem(GUARDIAN_KEY) || "null");
    if (guardian?.sub === decoded.sub) {
      return { ...decoded, angel_name: guardian.angel_name, angel_phone: guardian.angel_phone };
    }
  } catch {
    // Unreadable copy: it is replaced the next time the profile loads
  }
  return decoded;
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();
  const pathname = usePathname();

  const refreshing = useRef<Promise<string | null> | null>(null);

  // Clear all auth state and redirect
  const logout = useCallback(() => {
    localStorage.removeItem("accessToken");
    localStorage.removeItem("refreshToken");
    localStorage.removeItem(GUARDIAN_KEY);
    setAccessToken(null);
    setUser(null);
    router.push("/login");
  }, [router]);

  // Start using an access token, then load the details it doesn't contain
  const applyAccessToken = useCallback(async (token: string) => {
    localStorage.setItem("accessToken", token);
    setAccessToken(token);
    setUser(userFromToken(token));
    try {
      const res = await fetch(`${GATEWAY_API}/auth/me`, { headers: { Authorization: `Bearer ${token}` } });
      // Skip the result if the user logged out or switched account meanwhile
      if (!res.ok || localStorage.getItem("accessToken") !== token) return;
      const { id, name, angel_name, angel_phone } = await res.json();
      localStorage.setItem(GUARDIAN_KEY, JSON.stringify({ sub: String(id), angel_name, angel_phone }));
      setUser((current) => (current?.sub === String(id) ? { ...current, name, angel_name, angel_phone } : current));
    } catch (err) {
      console.error("Could not load the profile, using the saved copy:", err);
    }
  }, []);

  // Returns a new access token, or null. Logs out only if the server refuses
  // the session, not when the network or server is down.
  const refreshTokens = useCallback((): Promise<string | null> => {
    const run = async () => {
      const refreshToken = localStorage.getItem("refreshToken");
      if (!refreshToken) {
        logout();
        return null;
      }
      try {
        const res = await fetch(`${GATEWAY_API}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (res.status === 401) {
          logout();
          return null;
        }
        if (!res.ok) throw new Error(`Refresh failed with status ${res.status}`);

        const data = await res.json();
        localStorage.setItem("refreshToken", data.refresh_token);
        applyAccessToken(data.access_token);
        return data.access_token as string;
      } catch (err) {
        console.error("Token refresh failed:", err);
        return null;
      }
    };
    // Requests that need a new token at the same time share one refresh
    refreshing.current ??= run().finally(() => { refreshing.current = null; });
    return refreshing.current;
  }, [logout, applyAccessToken]);

  // Restore the session on mount
  useEffect(() => {
    const restore = async () => {
      const token = localStorage.getItem("accessToken");
      const saved = token ? userFromToken(token) : null;
      if (token && saved && saved.exp * 1000 > Date.now()) {
        applyAccessToken(token);
      } else if (localStorage.getItem("refreshToken")) {
        const renewed = await refreshTokens();
        // Offline: keep the user signed in, so SOS and the guardian's number stay available
        if (!renewed && token && saved && localStorage.getItem("refreshToken")) {
          setAccessToken(token);
          setUser(saved);
        }
      }
      setLoading(false);
    };
    restore();
  }, [applyAccessToken, refreshTokens]);

  // Refresh 2 minutes before expiry, and keep trying if that fails
  useEffect(() => {
    const decoded = accessToken ? decodeJwt(accessToken) : null;
    if (!decoded) return;

    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const refresh = async () => {
      const token = await refreshTokens();
      if (!token && !stopped) timer = setTimeout(refresh, 30 * 1000);
    };
    timer = setTimeout(refresh, Math.max(0, decoded.exp * 1000 - Date.now() - 2 * 60 * 1000));

    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [accessToken, refreshTokens]);

  // Authentication guards
  useEffect(() => {
    if (loading) return;

    const publicPaths = ["/login", "/signup"];
    const isPublic = publicPaths.includes(pathname);

    if (!user && !isPublic) {
      router.push("/login");
    } else if (user && isPublic) {
      router.push("/");
    }
  }, [user, pathname, loading, router]);

  const login = async (email: string, password: string) => {
    const res = await fetch(`${GATEWAY_API}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || "Invalid email or password");
    }

    const data = await res.json();
    localStorage.setItem("refreshToken", data.refresh_token);
    applyAccessToken(data.access_token);
    router.push("/");
  };

  const signup = async (email: string, password: string) => {
    const res = await fetch(`${GATEWAY_API}/auth/signup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || "Failed to sign up");
    }
  };

  // Wrapper around fetch that includes Auth tokens and handles 401 retries
  const apiFetch = useCallback(async (url: string, options: RequestInit = {}): Promise<Response> => {
    let token = accessToken;
    
    // If token is expired or missing, try a quick refresh
    if (token) {
      const decoded = decodeJwt(token);
      if (decoded && decoded.exp * 1000 <= Date.now()) {
        token = await refreshTokens();
      }
    }

    const headers = new Headers(options.headers || {});
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    let response = await fetch(url, { ...options, headers });

    // Handle 401 Unauthorized by attempting a token refresh and retrying
    if (response.status === 401) {
      const newToken = await refreshTokens();
      if (newToken) {
        const retriedHeaders = new Headers(options.headers || {});
        retriedHeaders.set("Authorization", `Bearer ${newToken}`);
        response = await fetch(url, { ...options, headers: retriedHeaders });
      }
    }

    return response;
  }, [accessToken, refreshTokens]);

  return (
    <AuthContext.Provider value={{ user, accessToken, loading, login, signup, logout, updateAccessToken: applyAccessToken, apiFetch }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
