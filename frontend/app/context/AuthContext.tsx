"use client";
import React, { createContext, useContext, useState, useEffect, useCallback } from "react";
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
  updateAccessToken: (token: string) => void;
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

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();
  const pathname = usePathname();

  // Clear all auth state and redirect
  const logout = useCallback(() => {
    localStorage.removeItem("accessToken");
    localStorage.removeItem("refreshToken");
    setAccessToken(null);
    setUser(null);
    router.push("/login");
  }, [router]);

  // Load tokens from localStorage on mount
  useEffect(() => {
    const loadTokens = () => {
      const token = localStorage.getItem("accessToken");
      if (token) {
        const decoded = decodeJwt(token);
        if (decoded && decoded.exp * 1000 > Date.now()) {
          setAccessToken(token);
          setUser(decoded);
        } else {
          // Token expired, clean up
          localStorage.removeItem("accessToken");
        }
      }
      setLoading(false);
    };
    loadTokens();
  }, []);

  // Perform token refresh
  const refreshTokens = useCallback(async (): Promise<string | null> => {
    const rToken = localStorage.getItem("refreshToken");
    if (!rToken) {
      logout();
      return null;
    }

    try {
      const res = await fetch(`${GATEWAY_API}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: rToken }),
      });

      if (!res.ok) {
        throw new Error("Refresh failed");
      }

      const data = await res.json();
      localStorage.setItem("accessToken", data.access_token);
      localStorage.setItem("refreshToken", data.refresh_token);
      setAccessToken(data.access_token);
      
      const decoded = decodeJwt(data.access_token);
      setUser(decoded);
      return data.access_token;
    } catch (err) {
      console.error("Token refresh failed:", err);
      logout();
      return null;
    }
  }, [logout]);

  // Check token expiration periodically and auto-refresh
  useEffect(() => {
    if (!accessToken) return;

    const decoded = decodeJwt(accessToken);
    if (!decoded) return;

    // Refresh 2 minutes before expiry
    const timeUntilExpiry = decoded.exp * 1000 - Date.now();
    const refreshTime = Math.max(0, timeUntilExpiry - 2 * 60 * 1000);

    const timer = setTimeout(() => {
      refreshTokens();
    }, refreshTime);

    return () => clearTimeout(timer);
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
    localStorage.setItem("accessToken", data.access_token);
    localStorage.setItem("refreshToken", data.refresh_token);
    setAccessToken(data.access_token);
    
    const decoded = decodeJwt(data.access_token);
    setUser(decoded);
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

  const updateAccessToken = useCallback((token: string) => {
    localStorage.setItem("accessToken", token);
    setAccessToken(token);
    const decoded = decodeJwt(token);
    setUser(decoded);
  }, []);

  return (
    <AuthContext.Provider value={{ user, accessToken, loading, login, signup, logout, updateAccessToken, apiFetch }}>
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
