"use client";
import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/app/context/AuthContext";
import AuthLayout from "@/components/AuthLayout";
import PasswordField from "@/components/PasswordField";

export default function SignupPage() {
  const { signup } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [created, setCreated] = useState(false);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (password.length < 8) {
      setError("Your password needs at least 8 characters.");
      return;
    }

    setBusy(true);
    try {
      await signup(email, password);
      setCreated(true);
      setTimeout(() => router.push("/login"), 2000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "We couldn't create your account. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout title="Create an account">
      <div aria-live="polite">
        {error && <p className="notice mb-6 border-ink font-medium">{error}</p>}
        {created && <p className="notice mb-6 border-safe">Your account is ready. Taking you to log in…</p>}
      </div>
      <form onSubmit={handleSubmit} className="space-y-5">
        <div>
          <label htmlFor="email" className="label">Email</label>
          <input
            id="email"
            type="email"
            required
            autoComplete="email"
            className="field"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <PasswordField
          id="password"
          label="Password"
          hint="At least 8 characters"
          autoComplete="new-password"
          value={password}
          onChange={setPassword}
        />
        <button type="submit" disabled={busy || created} className="btn btn-primary w-full">
          {busy ? "Creating…" : "Create account"}
        </button>
      </form>
      <p className="mt-6">Already have an account? <Link href="/login" className="link">Log in</Link></p>
    </AuthLayout>
  );
}
