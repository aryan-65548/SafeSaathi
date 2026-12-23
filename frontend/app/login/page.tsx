"use client";
import React, { useState } from "react";
import { useAuth } from "@/app/context/AuthContext";
import Link from "next/link";
import { Shield, Eye, EyeOff, Lock, Mail, AlertCircle, Loader, X } from "lucide-react";

const GATEWAY_API = process.env.NEXT_PUBLIC_GATEWAY_API || "http://localhost:8002";

export default function LoginPage() {
  const { login } = useAuth();
  
  // Normal Login State
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Forgot Password Modal State
  const [isForgotPasswordOpen, setIsForgotPasswordOpen] = useState(false);
  const [resetStep, setResetStep] = useState(1); // 1 = Request OTP, 2 = Submit Reset
  const [resetEmail, setResetEmail] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [resetMessage, setResetMessage] = useState("");
  const [resetError, setResetError] = useState("");
  const [resetLoading, setResetLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      await login(email, password);
    } catch (err: any) {
      setError(err.message || "Something went wrong. Please check your credentials.");
    } finally {
      setLoading(false);
    }
  };

  const handleRequestOtp = async () => {
    if (!resetEmail.trim() || resetLoading) return;
    setResetLoading(true);
    setResetError("");
    setResetMessage("");
    try {
      const res = await fetch(`${GATEWAY_API}/auth/forgot-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: resetEmail.trim() })
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || "Failed to send reset code.");
      }
      setResetStep(2);
      setResetMessage("If this email is registered, we have sent it a verification code.");
    } catch (err: any) {
      setResetError(err.message || "Error requesting OTP");
    } finally {
      setResetLoading(false);
    }
  };

  const handleResetPassword = async () => {
    if (!otpCode.trim() || !newPassword.trim() || resetLoading) return;
    setResetLoading(true);
    setResetError("");
    setResetMessage("");
    try {
      const res = await fetch(`${GATEWAY_API}/auth/reset-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: resetEmail.trim(),
          otp: otpCode.trim(),
          new_password: newPassword
        })
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || "Failed to reset password.");
      }
      setResetMessage("Password reset successfully! You can now close this modal and sign in.");
      // Auto-fill login field
      setEmail(resetEmail);
      setPassword("");
    } catch (err: any) {
      setResetError(err.message || "Error resetting password");
    } finally {
      setResetLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen flex items-center justify-center bg-[#070a13] overflow-hidden font-sans">
      {/* Decorative Glows */}
      <div className="absolute top-[-10%] left-[-10%] w-[50%] h-[50%] rounded-full bg-blue-500/10 blur-[120px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[50%] h-[50%] rounded-full bg-indigo-500/10 blur-[120px] pointer-events-none" />

      <div className="w-full max-w-md p-8 bg-slate-900/40 backdrop-blur-xl rounded-2xl border border-slate-800 shadow-2xl relative z-10 transition-all duration-300 hover:border-slate-700/80">
        
        {/* App Title */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center p-3 rounded-full bg-blue-500/10 border border-blue-500/20 mb-3 text-blue-400 animate-pulse">
            <Shield className="w-8 h-8" />
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-blue-400 to-indigo-400 bg-clip-text text-transparent">
            SafeSaathi
          </h1>
          <p className="text-sm text-slate-400 mt-2">
            Surat's Risk-Aware Personal Safety Portal
          </p>
        </div>

        {/* Error Notification */}
        {error && (
          <div className="mb-5 p-3 rounded-lg bg-red-500/10 border border-red-500/20 flex items-start gap-2.5 text-red-400 text-sm">
            <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {/* Login Form */}
        <form onSubmit={handleSubmit} className="space-y-5">
          {/* Email input */}
          <div className="space-y-1">
            <label className="text-xs font-semibold text-slate-400 tracking-wide uppercase">Email Address</label>
            <div className="relative">
              <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500" />
              <input
                type="email"
                required
                className="w-full pl-11 pr-4 py-3 bg-slate-950/60 border border-slate-800 rounded-xl text-white text-sm outline-none placeholder-slate-600 transition-all focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/10"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value);
                  setResetEmail(e.target.value);
                }}
              />
            </div>
          </div>

          {/* Password input */}
          <div className="space-y-1">
            <div className="flex justify-between items-center">
              <label className="text-xs font-semibold text-slate-400 tracking-wide uppercase">Password</label>
              <button
                type="button"
                onClick={() => {
                  setResetEmail(email);
                  setIsForgotPasswordOpen(true);
                }}
                className="text-xs text-blue-400 hover:text-blue-300 font-semibold transition-colors"
              >
                Forgot Password?
              </button>
            </div>
            <div className="relative">
              <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500" />
              <input
                type={showPassword ? "text" : "password"}
                required
                className="w-full pl-11 pr-11 py-3 bg-slate-950/60 border border-slate-800 rounded-xl text-white text-sm outline-none placeholder-slate-600 transition-all focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/10"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button"
                className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300 transition-colors"
                onClick={() => setShowPassword(!showPassword)}
              >
                {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
              </button>
            </div>
          </div>

          {/* Submit Button */}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 px-4 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 disabled:from-blue-800 disabled:to-indigo-800 disabled:cursor-not-allowed text-white text-sm font-semibold rounded-xl transition-all duration-200 transform hover:scale-[1.01] active:scale-[0.99] shadow-lg shadow-blue-500/15 flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <Loader className="w-4 h-4 animate-spin" />
                <span>Signing in...</span>
              </>
            ) : (
              <span>Sign In</span>
            )}
          </button>
        </form>

        {/* Route to Signup */}
        <div className="mt-8 text-center text-sm text-slate-500">
          New to SafeSaathi?{" "}
          <Link href="/signup" className="text-blue-400 hover:text-blue-300 font-semibold transition-colors">
            Create an account
          </Link>
        </div>
      </div>

      {/* Forgot Password Modal */}
      {isForgotPasswordOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 animate-in fade-in duration-205">
          <div className="w-full max-w-md p-6 bg-slate-900 border border-slate-800 rounded-2xl shadow-2xl relative space-y-5">
            <button
              onClick={() => {
                setIsForgotPasswordOpen(false);
                setResetStep(1);
                setResetMessage("");
                setResetError("");
              }}
              className="absolute top-4 right-4 text-slate-500 hover:text-white transition-colors"
            >
              <X className="w-5 h-5" />
            </button>

            <div>
              <h2 className="text-lg font-black text-white">Reset Password</h2>
              <p className="text-xs text-slate-400 mt-1">
                Recover your access using an OTP verification sent to your Gmail.
              </p>
            </div>

            {resetMessage && (
              <div className="p-3 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs font-semibold rounded-xl">
                {resetMessage}
              </div>
            )}

            {resetError && (
              <div className="p-3 bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold rounded-xl">
                {resetError}
              </div>
            )}

            {resetStep === 1 ? (
              <div className="space-y-4">
                <div className="space-y-1">
                  <label className="text-[10px] font-bold text-slate-450 uppercase tracking-wider">Email address</label>
                  <div className="relative">
                    <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                    <input
                      type="email"
                      placeholder="you@gmail.com"
                      value={resetEmail}
                      onChange={(e) => setResetEmail(e.target.value)}
                      className="w-full pl-10 pr-4 py-2.5 bg-slate-950/60 border border-slate-800 focus:border-blue-500/80 rounded-xl text-xs text-white outline-none"
                    />
                  </div>
                </div>

                <button
                  onClick={handleRequestOtp}
                  disabled={resetLoading || !resetEmail}
                  className="w-full py-2.5 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-950 disabled:text-slate-650 text-xs font-bold rounded-xl transition-all flex items-center justify-center gap-2"
                >
                  {resetLoading ? <Loader className="w-4 h-4 animate-spin" /> : null}
                  <span>Send Verification Code</span>
                </button>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="space-y-1">
                  <label className="text-[10px] font-bold text-slate-450 uppercase tracking-wider">Verification OTP (6-digits)</label>
                  <input
                    type="text"
                    maxLength={6}
                    placeholder="Enter 6-digit OTP"
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value)}
                    className="w-full px-4 py-2.5 bg-slate-950/60 border border-slate-800 focus:border-blue-500/80 rounded-xl text-xs text-white outline-none text-center font-mono tracking-widest text-lg"
                  />
                </div>

                <div className="space-y-1">
                  <label className="text-[10px] font-bold text-slate-450 uppercase tracking-wider">New Password</label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
                    <input
                      type="password"
                      placeholder="Enter new password (min 8 chars)"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      className="w-full pl-10 pr-4 py-2.5 bg-slate-950/60 border border-slate-800 focus:border-blue-500/80 rounded-xl text-xs text-white outline-none"
                    />
                  </div>
                </div>

                <div className="flex gap-3">
                  <button
                    onClick={() => setResetStep(1)}
                    className="flex-1 py-2.5 bg-slate-950 hover:bg-slate-850 border border-slate-800 text-xs font-bold rounded-xl text-slate-350"
                  >
                    Back
                  </button>
                  <button
                    onClick={handleResetPassword}
                    disabled={resetLoading || !otpCode || newPassword.length < 8}
                    className="flex-1 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-950 disabled:text-slate-650 text-xs font-bold rounded-xl transition-all flex items-center justify-center gap-2"
                  >
                    {resetLoading ? <Loader className="w-4 h-4 animate-spin" /> : null}
                    <span>Reset Password</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
