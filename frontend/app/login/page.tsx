"use client";
import React, { useState } from "react";
import Link from "next/link";
import { useAuth } from "@/app/context/AuthContext";
import AuthLayout from "@/components/AuthLayout";
import PasswordField from "@/components/PasswordField";

const GATEWAY_API = process.env.NEXT_PUBLIC_GATEWAY_API || "http://localhost:8002";

async function post(path: string, body: object, fallback: string) {
  const res = await fetch(`${GATEWAY_API}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (!res.ok) {
    const problem = await res.json().catch(() => null);
    throw new Error(typeof problem?.detail === "string" ? problem.detail : fallback);
  }
}

export default function LoginPage() {
  const { login } = useAuth();
  const [step, setStep] = useState<"login" | "request-code" | "enter-code">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const goTo = (next: typeof step, message = "") => {
    setStep(next);
    setError("");
    setNotice(message);
  };

  const submit = (action: () => Promise<void>) => async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const requestCode = async () => {
    await post("/auth/forgot-password", { email: email.trim() }, "We couldn't send the code. Check the email address.");
    goTo("enter-code", `If ${email.trim()} has an account, we've emailed it a 6-digit code.`);
  };

  const resetPassword = async () => {
    await post(
      "/auth/reset-password",
      { email: email.trim(), otp: code.trim(), new_password: newPassword },
      "We couldn't change your password. Please try again."
    );
    setPassword("");
    setCode("");
    setNewPassword("");
    goTo("login", "Your password is changed. Log in with the new one.");
  };

  const messages = (
    <div aria-live="polite">
      {error && <p className="notice mb-6 border-ink font-medium">{error}</p>}
      {notice && <p className="notice mb-6 border-safe">{notice}</p>}
    </div>
  );

  const emailField = (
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
  );

  if (step === "request-code") {
    return (
      <AuthLayout title="Reset your password">
        {messages}
        <form key={step} onSubmit={submit(requestCode)} className="space-y-5">
          {emailField}
          <button type="submit" disabled={busy} className="btn btn-primary w-full">
            {busy ? "Sending…" : "Email me a code"}
          </button>
        </form>
        <p className="mt-6"><button className="link" onClick={() => goTo("login")}>Back to log in</button></p>
      </AuthLayout>
    );
  }

  if (step === "enter-code") {
    return (
      <AuthLayout title="Choose a new password">
        {messages}
        <form key={step} onSubmit={submit(resetPassword)} className="space-y-5">
          <div>
            <label htmlFor="code" className="label">6-digit code</label>
            <input
              id="code"
              required
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              maxLength={6}
              title="The 6 digits from the email"
              className="field max-w-36 tracking-widest"
              value={code}
              onChange={(e) => setCode(e.target.value)}
            />
          </div>
          <PasswordField
            id="new-password"
            label="New password"
            hint="At least 8 characters"
            autoComplete="new-password"
            value={newPassword}
            onChange={setNewPassword}
          />
          <button type="submit" disabled={busy || newPassword.length < 8} className="btn btn-primary w-full">
            {busy ? "Saving…" : "Change password"}
          </button>
        </form>
        <p className="mt-6">
          <button className="link" onClick={() => goTo("request-code")}>Send another code</button>
        </p>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="Log in">
      {messages}
      <form key={step} onSubmit={submit(() => login(email, password))} className="space-y-5">
        {emailField}
        <PasswordField
          id="password"
          label="Password"
          autoComplete="current-password"
          value={password}
          onChange={setPassword}
        />
        <button type="submit" disabled={busy} className="btn btn-primary w-full">
          {busy ? "Logging in…" : "Log in"}
        </button>
      </form>
      <p className="mt-6"><button className="link" onClick={() => goTo("request-code")}>Forgot your password?</button></p>
      <p className="mt-3">New here? <Link href="/signup" className="link">Create an account</Link></p>
    </AuthLayout>
  );
}
