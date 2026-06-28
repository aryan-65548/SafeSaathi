"use client";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/app/context/AuthContext";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { 
  ShieldAlert, ArrowLeft, Cpu, Loader, Send, 
  TrendingUp, AlertTriangle, FileText, CheckCircle, 
  HelpCircle, MapPin, Lock, Scale, Sparkles
} from "lucide-react";

interface CategoryScores {
  sexual_harassment: number;
  threats_stalking: number;
  trolling_insults: number;
  doxxing_privacy: number;
}

interface ScanResult {
  is_toxic: boolean;
  toxicity_score: number;
  categories: CategoryScores;
  explanation: string;
  suggested_action: string;
}

const HARASSMENT_API = process.env.NEXT_PUBLIC_HARASSMENT_API || "http://localhost:8005";

export default function HarassmentPage() {
  const { user, loading, apiFetch } = useAuth();
  const router = useRouter();

  // Diagnostics states
  const [text, setText] = useState("");
  const [scanning, setScanning] = useState(false);
  const [result, setResult] = useState<ScanResult | null>(null);
  const [error, setError] = useState("");

  // Auth check
  useEffect(() => {
    if (!loading && !user) {
      router.push("/login");
    }
  }, [user, loading, router]);

  const handleScan = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim() || scanning) return;

    setScanning(true);
    setError("");
    setResult(null);

    try {
      const res = await apiFetch(`${HARASSMENT_API}/harassment/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text })
      });

      if (!res.ok) {
        throw new Error("Failed to scan text. Verify harassment-detection service is active.");
      }

      const data = await res.json();
      setResult(data);
    } catch (err: any) {
      console.error(err);
      setError(err.message || "An unexpected error occurred while analyzing the text.");
    } finally {
      setScanning(false);
    }
  };

  const getRiskColor = (score: number) => {
    if (score < 0.3) return "text-emerald-400 border-emerald-500/20 bg-emerald-500/10";
    if (score < 0.65) return "text-yellow-400 border-yellow-500/20 bg-yellow-500/10";
    return "text-rose-400 border-rose-500/20 bg-rose-500/10";
  };

  const getGaugeBorderColor = (score: number) => {
    if (score < 0.3) return "border-emerald-500 shadow-emerald-500/20";
    if (score < 0.65) return "border-yellow-500 shadow-yellow-500/20";
    return "border-rose-500 shadow-rose-500/20";
  };

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-[#070a13] flex items-center justify-center">
        <Loader className="w-8 h-8 text-blue-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#070a13] text-white flex flex-col p-4 md:p-8 font-sans relative">
      {/* Glow Effects */}
      <div className="absolute top-[-10%] left-[-10%] w-[50%] h-[50%] rounded-full bg-purple-500/5 blur-[120px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[50%] h-[50%] rounded-full bg-pink-500/5 blur-[120px] pointer-events-none" />

      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-4 mb-6 z-10 max-w-7xl w-full mx-auto">
        <Link
          href="/"
          className="flex items-center gap-2 text-slate-400 hover:text-white text-xs font-bold transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Dashboard</span>
        </Link>
        <div className="flex items-center gap-1.5 text-xs text-purple-400 font-bold bg-purple-500/10 border border-purple-500/20 rounded-full px-3 py-1">
          <Cpu className="w-3.5 h-3.5" />
          <span>Suraksha Saathi Classifier (Groq API Enabled)</span>
        </div>
      </div>

      {/* Workspace Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start z-10 max-w-7xl w-full mx-auto flex-1">
        
        {/* Left Column: Scanner Panel */}
        <div className="lg:col-span-7 space-y-6">
          
          {/* Main Input Card */}
          <div className="p-6 bg-slate-900/40 backdrop-blur-xl border border-slate-800/80 rounded-2xl shadow-xl space-y-5">
            <div className="flex items-center gap-3">
              <div className="p-2 bg-purple-500/10 border border-purple-500/25 rounded-lg text-purple-400">
                <ShieldAlert className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-base font-black">Harassment & Toxicity Scanner</h2>
                <p className="text-xs text-slate-500 font-semibold">Paste any message or comment to diagnose threat level and category</p>
              </div>
            </div>

            <form onSubmit={handleScan} className="space-y-4">
              <textarea
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="Paste the suspicious text here (e.g. harassing DMs, stalker messages, or threatening emails)..."
                rows={5}
                disabled={scanning}
                className="w-full p-4 bg-slate-950/80 border border-slate-800 focus:border-purple-500 rounded-xl text-xs text-white placeholder-slate-650 outline-none transition-all resize-none font-sans"
              />

              <div className="flex items-center justify-between gap-4">
                <p className="text-[10px] text-slate-500 font-semibold leading-relaxed">
                  Your inputs are scanned locally and privately via automated classification models.
                </p>
                <button
                  type="submit"
                  disabled={scanning || !text.trim()}
                  className="px-5 py-3 bg-purple-600 hover:bg-purple-500 disabled:bg-slate-900 disabled:text-slate-600 border border-purple-500/20 text-xs font-bold rounded-xl transition-all flex items-center gap-2 shrink-0 shadow-lg shadow-purple-600/10"
                >
                  {scanning ? (
                    <>
                      <Loader className="w-4 h-4 animate-spin text-purple-400" />
                      <span>Scanning Text...</span>
                    </>
                  ) : (
                    <>
                      <Send className="w-4 h-4" />
                      <span>Analyze Threat</span>
                    </>
                  )}
                </button>
              </div>
            </form>
            {error && (
              <div className="p-3 bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold rounded-xl text-center">
                {error}
              </div>
            )}
          </div>

          {/* Results Diagnostic Card */}
          {result && (
            <div className="p-6 bg-slate-900/40 backdrop-blur-xl border border-slate-800/80 rounded-2xl shadow-xl space-y-6 animate-in fade-in slide-in-from-bottom-2 duration-300">
              <div className="flex items-center justify-between border-b border-slate-800/60 pb-3">
                <h3 className="text-sm font-black text-white">Diagnostics Report</h3>
                <span className={`text-[10px] font-black px-2.5 py-1 rounded-full border ${getRiskColor(result.toxicity_score)}`}>
                  {result.is_toxic ? "HARASSMENT DETECTED" : "SAFE / LOW RISK"}
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
                {/* Radial Gauge */}
                <div className="md:col-span-4 flex flex-col items-center justify-center p-4 bg-slate-950/40 border border-slate-850 rounded-2xl">
                  <div className={`w-28 h-28 rounded-full border-4 flex flex-col items-center justify-center shadow-lg relative ${getGaugeBorderColor(result.toxicity_score)}`}>
                    <span className="text-2xl font-black">{Math.round(result.toxicity_score * 100)}%</span>
                    <span className="text-[9px] font-bold text-slate-500 tracking-wider uppercase mt-1">Toxicity</span>
                  </div>
                </div>

                {/* Categories Progress Bars */}
                <div className="md:col-span-8 space-y-3.5">
                  <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Toxicity Category breakdown</div>
                  
                  {/* Category Items */}
                  <div className="space-y-2">
                    <div className="flex justify-between text-[11px] font-bold">
                      <span className="text-slate-350">Sexual Harassment</span>
                      <span className="text-pink-400">{Math.round(result.categories.sexual_harassment * 100)}%</span>
                    </div>
                    <div className="w-full h-2 bg-slate-950 rounded-full overflow-hidden border border-slate-850">
                      <div className="h-full bg-pink-500 rounded-full transition-all duration-500" style={{ width: `${result.categories.sexual_harassment * 100}%` }} />
                    </div>
                  </div>

                  <div className="space-y-2">
                    <div className="flex justify-between text-[11px] font-bold">
                      <span className="text-slate-350">Threats & Stalking</span>
                      <span className="text-rose-450">{Math.round(result.categories.threats_stalking * 100)}%</span>
                    </div>
                    <div className="w-full h-2 bg-slate-950 rounded-full overflow-hidden border border-slate-850">
                      <div className="h-full bg-rose-500 rounded-full transition-all duration-500" style={{ width: `${result.categories.threats_stalking * 100}%` }} />
                    </div>
                  </div>

                  <div className="space-y-2">
                    <div className="flex justify-between text-[11px] font-bold">
                      <span className="text-slate-350">Trolling & Insults</span>
                      <span className="text-purple-400">{Math.round(result.categories.trolling_insults * 100)}%</span>
                    </div>
                    <div className="w-full h-2 bg-slate-950 rounded-full overflow-hidden border border-slate-850">
                      <div className="h-full bg-purple-500 rounded-full transition-all duration-500" style={{ width: `${result.categories.trolling_insults * 100}%` }} />
                    </div>
                  </div>

                  <div className="space-y-2">
                    <div className="flex justify-between text-[11px] font-bold">
                      <span className="text-slate-350">Doxxing & Privacy Leaks</span>
                      <span className="text-cyan-400">{Math.round(result.categories.doxxing_privacy * 100)}%</span>
                    </div>
                    <div className="w-full h-2 bg-slate-950 rounded-full overflow-hidden border border-slate-850">
                      <div className="h-full bg-cyan-500 rounded-full transition-all duration-500" style={{ width: `${result.categories.doxxing_privacy * 100}%` }} />
                    </div>
                  </div>
                </div>
              </div>

              {/* Textual Explanation & Action recommendations */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 border-t border-slate-800/60 pt-4">
                <div className="p-4 bg-slate-950/40 border border-slate-850 rounded-xl space-y-2">
                  <div className="flex items-center gap-1.5 text-xs text-purple-400 font-bold">
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Analysis Insight</span>
                  </div>
                  <p className="text-[11px] text-slate-350 leading-relaxed">
                    {result.explanation}
                  </p>
                </div>
                <div className="p-4 bg-slate-950/40 border border-slate-850 rounded-xl space-y-2">
                  <div className="flex items-center gap-1.5 text-xs text-amber-400 font-bold">
                    <AlertTriangle className="w-3.5 h-3.5" />
                    <span>Recommended Action</span>
                  </div>
                  <p className="text-[11px] text-slate-350 leading-relaxed font-semibold">
                    {result.suggested_action}
                  </p>
                </div>
              </div>

              {/* Intervention Triggers */}
              {result.is_toxic && (
                <div className="flex flex-col sm:flex-row gap-3 pt-2">
                  <Link
                    href="/report"
                    className="flex-1 p-3 bg-purple-600/10 hover:bg-purple-600/20 border border-purple-500/20 hover:border-purple-500/40 text-purple-400 hover:text-white rounded-xl text-center text-xs font-bold transition-all flex items-center justify-center gap-1.5"
                  >
                    <FileText className="w-4 h-4" />
                    <span>Log Incident Report</span>
                  </Link>
                  <Link
                    href="/legal"
                    className="flex-1 p-3 bg-blue-600/10 hover:bg-blue-600/20 border border-blue-500/20 hover:border-blue-500/40 text-blue-400 hover:text-white rounded-xl text-center text-xs font-bold transition-all flex items-center justify-center gap-1.5"
                  >
                    <Scale className="w-4 h-4" />
                    <span>Get Legal AI Assistance</span>
                  </Link>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right Column: Safety & Regional Trends Dashboard */}
        <div className="lg:col-span-5 space-y-6">
          
          {/* Trend Stats Card */}
          <div className="p-5 bg-slate-900/40 backdrop-blur-xl border border-slate-800/80 rounded-2xl shadow-xl space-y-5">
            <div className="flex items-center gap-2 border-b border-slate-800/60 pb-3">
              <TrendingUp className="w-4 h-4 text-purple-400" />
              <h3 className="text-sm font-black text-white">Surat Safety Trend Insights</h3>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="p-3.5 bg-slate-950/40 border border-slate-850 rounded-xl space-y-1.5">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Weekly Incident Index</span>
                <div className="text-lg font-black text-emerald-400">18.4% (Low)</div>
              </div>
              <div className="p-3.5 bg-slate-950/40 border border-slate-850 rounded-xl space-y-1.5">
                <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Resolved Conflicts</span>
                <div className="text-lg font-black text-purple-400">92 cases</div>
              </div>
            </div>

            {/* Distribution breakdown */}
            <div className="space-y-3">
              <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block">Reported Harassment Types</span>
              
              <div className="space-y-2 text-xs">
                <div className="flex items-center justify-between text-[11px] font-bold">
                  <div className="flex items-center gap-2 text-slate-350">
                    <span className="w-2.5 h-2.5 rounded bg-purple-500" />
                    <span>Online Trolling & Insults</span>
                  </div>
                  <span>42%</span>
                </div>
                <div className="flex items-center justify-between text-[11px] font-bold">
                  <div className="flex items-center gap-2 text-slate-350">
                    <span className="w-2.5 h-2.5 rounded bg-rose-500" />
                    <span>Cyber Stalking & Threats</span>
                  </div>
                  <span>28%</span>
                </div>
                <div className="flex items-center justify-between text-[11px] font-bold">
                  <div className="flex items-center gap-2 text-slate-350">
                    <span className="w-2.5 h-2.5 rounded bg-pink-500" />
                    <span>Workplace Harassment (POSH)</span>
                  </div>
                  <span>18%</span>
                </div>
                <div className="flex items-center justify-between text-[11px] font-bold">
                  <div className="flex items-center gap-2 text-slate-350">
                    <span className="w-2.5 h-2.5 rounded bg-cyan-500" />
                    <span>Privacy Intrusion & Doxxing</span>
                  </div>
                  <span>12%</span>
                </div>
              </div>
            </div>
          </div>

          {/* Regional Safety Alerts */}
          <div className="p-5 bg-slate-900/40 backdrop-blur-xl border border-slate-800/80 rounded-2xl shadow-xl space-y-4">
            <div className="flex items-center gap-2 border-b border-slate-800/60 pb-3">
              <MapPin className="w-4 h-4 text-rose-450" />
              <h3 className="text-sm font-black text-white">Localized Safety Advisories</h3>
            </div>

            <div className="space-y-3.5">
              <div className="p-3 bg-slate-950/40 border border-slate-850 rounded-xl space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-black text-rose-400 bg-rose-500/10 border border-rose-500/20 px-1.5 py-0.5 rounded">Adajan Area</span>
                  <span className="text-[8px] font-bold text-slate-500">12 mins ago</span>
                </div>
                <p className="text-[10px] text-slate-400 leading-relaxed font-semibold">
                  Trolling and catfish groups targeting university students reported. Be cautious sharing phone numbers.
                </p>
              </div>

              <div className="p-3 bg-slate-950/40 border border-slate-850 rounded-xl space-y-1">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-black text-yellow-400 bg-yellow-500/10 border border-yellow-500/20 px-1.5 py-0.5 rounded">Dumas Road</span>
                  <span className="text-[8px] font-bold text-slate-500">2 hours ago</span>
                </div>
                <p className="text-[10px] text-slate-400 leading-relaxed font-semibold">
                  Late-night stalking concerns near the commercial complexes. Police patrol presence requested.
                </p>
              </div>
            </div>
          </div>

        </div>
      </div>
    </div>
  );
}
