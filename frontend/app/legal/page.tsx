"use client";
import React, { useEffect } from "react";
import { useAuth } from "@/app/context/AuthContext";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Scale, ArrowLeft, Cpu, Loader } from "lucide-react";

export default function LegalPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) {
      router.push("/login");
    }
  }, [user, loading, router]);

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-[#070a13] flex items-center justify-center">
        <Loader className="w-8 h-8 text-blue-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#070a13] text-white flex flex-col justify-center items-center p-6 relative font-sans">
      <div className="absolute top-[-10%] left-[-10%] w-[50%] h-[50%] rounded-full bg-blue-500/5 blur-[120px] pointer-events-none" />
      
      <div className="max-w-md w-full text-center p-8 bg-slate-900/40 backdrop-blur-xl border border-slate-800 rounded-2xl relative">
        <div className="inline-flex items-center justify-center p-4 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400 mb-6">
          <Scale className="w-8 h-8" />
        </div>
        
        <h1 className="text-2xl font-black mb-3">Legal Aid Assistant</h1>
        <div className="flex justify-center items-center gap-1.5 text-xs text-blue-500 font-bold bg-blue-500/10 border border-blue-500/20 rounded-full px-3 py-1 w-max mx-auto mb-6">
          <Cpu className="w-3.5 h-3.5" />
          <span>Under Active Development (Module 3)</span>
        </div>

        <p className="text-slate-400 text-sm leading-relaxed mb-8">
          This service will feature a BNS/IPC matching model and an LLM-based virtual legal assistant. It acts as an easy-to-understand reference for legal sections (POSH Act, Domestic Violence Act) and helper for FIR filings.
        </p>

        <div className="space-y-4">
          <Link
            href="/"
            className="inline-flex items-center gap-2 text-xs font-bold text-slate-400 hover:text-white transition-colors bg-slate-800/50 hover:bg-slate-800 border border-slate-800 hover:border-slate-700 px-5 py-3 rounded-xl w-full justify-center"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Return to Dashboard</span>
          </Link>
        </div>
      </div>
    </div>
  );
}
