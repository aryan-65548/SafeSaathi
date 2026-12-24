"use client";
import { useState } from "react";
import { useAuth } from "@/app/context/AuthContext";

const GATEWAY_API = process.env.NEXT_PUBLIC_GATEWAY_API || "http://localhost:8002";

interface Profile {
  name?: string;
  angel_name?: string;
  angel_phone?: string;
}

/** Saves the given profile fields and leaves the rest as they are. `save` returns whether it worked. */
export function useSaveProfile() {
  const { apiFetch, updateAccessToken } = useAuth();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const save = async (profile: Profile) => {
    setSaving(true);
    setError("");
    try {
      const res = await apiFetch(`${GATEWAY_API}/auth/profile`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(profile)
      });
      const data = await res.json().catch(() => null);
      if (!res.ok) {
        setError(typeof data?.detail === "string" ? data.detail : "We couldn't save that. Please try again.");
        return false;
      }
      await updateAccessToken(data.access_token);
      return true;
    } catch {
      setError("We couldn't reach the server. Check your connection and try again.");
      return false;
    } finally {
      setSaving(false);
    }
  };

  return { save, saving, error, setError };
}
