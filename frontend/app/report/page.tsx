"use client";
import React, { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { useAuth } from "@/app/context/AuthContext";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  AlertOctagon, ArrowLeft, Cpu, Loader, CheckCircle2,
  Calendar, Shield, ShieldAlert, Download, Search, Filter,
  Navigation, FileText, User, UserX, Clock, MapPin,
  ChevronUp, ChevronDown, Mic, MicOff
} from "lucide-react";

// Load map dynamically to prevent SSR errors
const ReportMap = dynamic(() => import("@/components/ReportMap"), {
  ssr: false,
  loading: () => (
    <div className="w-full h-[220px] rounded-xl border border-slate-800 bg-slate-950/60 flex items-center justify-center">
      <Loader className="w-6 h-6 text-blue-500 animate-spin" />
    </div>
  )
});

const REPORTING_API = process.env.NEXT_PUBLIC_REPORTING_API || "http://localhost:8003";

const CATEGORIES = ["sexual-assault", "assault", "stalking", "theft", "eve-teasing", "harassment"];

const PAGE_SIZE = 50;

export default function ReportPage() {
  const { user, loading, apiFetch } = useAuth();
  const router = useRouter();

  // Form states
  const [rawText, setRawText] = useState("");
  const [location, setLocation] = useState<{ lat: number; lon: number } | null>(null);
  const [category, setCategory] = useState(""); // empty = detect from the text
  const [occurredAt, setOccurredAt] = useState(""); // local time; empty = now
  const [anonymous, setAnonymous] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [lastSubmission, setLastSubmission] = useState<any>(null);

  // Incident feed states
  const [incidents, setIncidents] = useState<any[]>([]);
  const [loadingFeed, setLoadingFeed] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const feedRequest = useRef(0);
  const [searchQuery, setSearchQuery] = useState("");
  const [filterCategory, setFilterCategory] = useState("all");
  const [pdfDownloadingId, setPdfDownloadingId] = useState<number | null>(null);

  // Voice states
  const [isListening, setIsListening] = useState(false);
  const [recognition, setRecognition] = useState<any>(null);

  // Initialize SpeechRecognition
  useEffect(() => {
    if (typeof window !== "undefined") {
      const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
      if (SpeechRecognition) {
        const rec = new SpeechRecognition();
        rec.continuous = true;
        rec.interimResults = true;
        rec.lang = "en-IN";
        
        rec.onresult = (event: any) => {
          let interimTranscript = "";
          let finalTranscript = "";

          for (let i = event.resultIndex; i < event.results.length; ++i) {
            if (event.results[i].isFinal) {
              finalTranscript += event.results[i][0].transcript;
            } else {
              interimTranscript += event.results[i][0].transcript;
            }
          }

          if (finalTranscript) {
            setRawText(prev => prev + (prev.endsWith(" ") || prev === "" ? "" : " ") + finalTranscript);
          }
        };

        rec.onerror = (err: any) => {
          console.error("Speech recognition error:", err);
          setIsListening(false);
        };

        rec.onend = () => {
          setIsListening(false);
        };

        setRecognition(rec);
      }
    }
  }, []);

  const toggleListening = () => {
    if (!recognition) {
      alert("Speech recognition is not supported in this browser. Please use Chrome, Safari or Edge.");
      return;
    }

    if (isListening) {
      recognition.stop();
      setIsListening(false);
    } else {
      try {
        recognition.start();
        setIsListening(true);
      } catch (err) {
        console.error("Failed to start speech recognition:", err);
      }
    }
  };

  // Auth Guard
  useEffect(() => {
    if (!loading && !user) {
      router.push("/login");
    }
  }, [user, loading, router]);

  // Load feed on mount
  const fetchIncidents = async (olderThan?: number) => {
    const request = ++feedRequest.current;
    if (!olderThan) setLoadingFeed(true);
    try {
      const params = new URLSearchParams({ limit: String(PAGE_SIZE) });
      if (olderThan) params.set("before", String(olderThan));
      if (filterCategory !== "all") params.set("category", filterCategory);
      const res = await apiFetch(`${REPORTING_API}/incidents?${params}`);
      // Ignore answers to an older filter
      if (res.ok && request === feedRequest.current) {
        const data = await res.json();
        setIncidents(prev => (olderThan ? [...prev, ...data] : data));
        setHasMore(data.length === PAGE_SIZE);
      }
    } catch (err) {
      console.error("Failed to load incidents:", err);
    } finally {
      setLoadingFeed(false);
    }
  };

  useEffect(() => {
    if (user) {
      fetchIncidents();
    }
  }, [user, filterCategory]);

  // Form Submission
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rawText.trim()) {
      setSubmitError("Please describe the incident narrative");
      return;
    }
    if (!location) {
      setSubmitError("Please select a location on the map");
      return;
    }

    setSubmitting(true);
    setSubmitError("");
    setLastSubmission(null);

    try {
      const res = await apiFetch(`${REPORTING_API}/incidents/report`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_text: rawText,
          lat: location.lat,
          lon: location.lon,
          anonymous,
          category: category || undefined,
          occurred_at: occurredAt ? new Date(occurredAt).toISOString() : undefined
        })
      });

      if (res.ok) {
        const data = await res.json();
        setLastSubmission(data);
        setRawText("");
        setCategory("");
        setOccurredAt("");
        setLocation(null);
        // Refresh incidents feed
        fetchIncidents();
      } else {
        const errData = await res.json().catch(() => ({}));
        // Validation problems arrive as a list
        const detail = Array.isArray(errData.detail)
          ? errData.detail.map((d: { msg: string }) => d.msg.replace("Value error, ", "")).join(". ")
          : errData.detail;
        setSubmitError(detail || "Failed to submit incident report");
      }
    } catch (err) {
      console.error("Error submitting report:", err);
      setSubmitError("Network connection failure");
    } finally {
      setSubmitting(false);
    }
  };

  // Download PDF ReportLab report
  const downloadPdf = async (incidentId: number) => {
    setPdfDownloadingId(incidentId);
    try {
      const res = await apiFetch(`${REPORTING_API}/incidents/${incidentId}/pdf`);
      if (!res.ok) throw new Error("Could not fetch PDF report");

      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `safesaathi_report_${incidentId}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error(err);
      alert("Failed to download PDF report");
    } finally {
      setPdfDownloadingId(null);
    }
  };

  // Vote Handler
  const handleVote = async (incidentId: number, type: "upvote" | "downvote") => {
    try {
      const res = await apiFetch(`${REPORTING_API}/incidents/${incidentId}/${type}`, { method: "POST" });
      if (!res.ok) return;
      const { upvotes, downvotes, my_vote } = await res.json();
      setIncidents(prev => prev.map(inc => (inc.id === incidentId ? { ...inc, upvotes, downvotes, my_vote } : inc)));
    } catch (err) {
      console.error("Vote failed:", err);
    }
  };

  // Search covers the reports loaded so far; the category filter is applied by the server
  const filteredIncidents = incidents.filter(inc => {
    return inc.redacted_text.toLowerCase().includes(searchQuery.toLowerCase()) ||
      inc.category.toLowerCase().includes(searchQuery.toLowerCase());
  });

  // Helper colors
  const getSeverityColor = (sev: number) => {
    if (sev >= 4) return "text-red-400 bg-red-500/10 border-red-500/20";
    if (sev >= 2.5) return "text-yellow-400 bg-yellow-500/10 border-yellow-500/20";
    return "text-emerald-400 bg-emerald-500/10 border-emerald-500/20";
  };

  if (loading || !user) {
    return (
      <div className="min-h-screen bg-[#070a13] flex items-center justify-center">
        <Loader className="w-8 h-8 text-blue-500 animate-spin" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#070a13] text-white flex flex-col p-4 md:p-8 font-sans">
      {/* Background gradients */}
      <div className="absolute top-[-10%] left-[-10%] w-[50%] h-[50%] rounded-full bg-orange-500/5 blur-[120px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[50%] h-[50%] rounded-full bg-blue-500/5 blur-[120px] pointer-events-none" />

      {/* Main navigation header */}
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-4 mb-6 z-10">
        <Link
          href="/"
          className="flex items-center gap-2 text-slate-400 hover:text-white text-xs font-bold transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Dashboard</span>
        </Link>
        <div className="flex items-center gap-1.5 text-xs text-blue-400 font-bold bg-blue-500/10 border border-blue-500/20 rounded-full px-3 py-1">
          <Cpu className="w-3.5 h-3.5" />
          <span>Safety Reporting Hub</span>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start z-10 max-w-7xl w-full mx-auto">
        {/* Left Column: Input Form & NLP Validation Card */}
        <div className="lg:col-span-5 space-y-6">
          <div className="p-6 bg-slate-900/40 backdrop-blur-xl border border-slate-800/80 rounded-2xl shadow-xl">
            <h1 className="text-xl font-black tracking-tight mb-1 text-white flex items-center gap-2">
              <ShieldAlert className="w-5 h-5 text-red-500" />
              <span>Report Threat Incident</span>
            </h1>
            <p className="text-xs text-slate-500 mb-4">
              Others see your description, a rough location and the hour, never your name. Please don&apos;t name other people.
            </p>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <div className="flex justify-between items-center mb-1.5">
                  <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-400">
                    Narrative Description
                  </label>
                  <button
                    type="button"
                    onClick={toggleListening}
                    className={`flex items-center gap-1.5 text-[9px] font-extrabold px-2.5 py-0.5 rounded border transition-all ${
                      isListening
                        ? "bg-red-500/10 text-red-400 border-red-500/20 animate-pulse"
                        : "bg-slate-900 hover:bg-slate-850 text-slate-400 hover:text-white border-slate-800"
                    }`}
                  >
                    {isListening ? (
                      <>
                        <Mic className="w-3 h-3 text-red-400 text-red-500 animate-pulse" />
                        <span>Listening...</span>
                      </>
                    ) : (
                      <>
                        <Mic className="w-3 h-3 text-slate-400" />
                        <span>Voice Input</span>
                      </>
                    )}
                  </button>
                </div>
                <textarea
                  className="w-full h-32 px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-white placeholder-slate-500 outline-none focus:border-blue-500 transition-all duration-200 resize-none"
                  placeholder="Describe what happened. Phone numbers, emails, vehicle plates, and phrases like &quot;my name is...&quot; or &quot;I live at...&quot; are hidden automatically."
                  maxLength={5000}
                  value={rawText}
                  onChange={e => setRawText(e.target.value)}
                />
              </div>

              <div>
                <label htmlFor="category" className="block text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">
                  What happened?
                </label>
                <select
                  id="category"
                  value={category}
                  onChange={e => setCategory(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-white outline-none focus:border-blue-500 capitalize"
                >
                  <option value="">Not sure, detect from my description</option>
                  {CATEGORIES.map(cat => (
                    <option key={cat} value={cat}>{cat.replace("-", " ")}</option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="occurred-at" className="block text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1.5">
                  When did it happen? <span className="normal-case font-normal text-slate-500">Leave empty for just now</span>
                </label>
                <input
                  id="occurred-at"
                  type="datetime-local"
                  value={occurredAt}
                  onChange={e => setOccurredAt(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-white outline-none focus:border-blue-500 [color-scheme:dark]"
                />
              </div>

              <div>
                <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1.5 flex justify-between">
                  <span>Incident Location</span>
                  {location ? (
                    <span className="text-blue-400 normal-case font-semibold">
                      Selected: {location.lat.toFixed(4)}, {location.lon.toFixed(4)}
                    </span>
                  ) : (
                    <span className="text-slate-500 normal-case font-normal">
                      Click map to choose location
                    </span>
                  )}
                </label>
                <ReportMap
                  selectedLocation={location}
                  onLocationSelect={(lat, lon) => setLocation({ lat, lon })}
                />
              </div>

              <div className="flex items-center justify-between bg-slate-950 p-3 rounded-xl border border-slate-800/80">
                <div className="flex flex-col gap-0.5">
                  <span className="text-xs font-bold text-slate-300">Anonymize Report</span>
                  <span className="text-[10px] text-slate-500">Hide your user details from the public feed</span>
                </div>
                <button
                  type="button"
                  onClick={() => setAnonymous(!anonymous)}
                  className={`w-10 h-6 flex items-center rounded-full p-0.5 transition-colors duration-200 ${
                    anonymous ? "bg-blue-600" : "bg-slate-800"
                  }`}
                >
                  <div
                    className={`bg-white w-5 h-5 rounded-full shadow-md transform transition-transform duration-200 ${
                      anonymous ? "translate-x-4" : "translate-x-0"
                    }`}
                  />
                </button>
              </div>

              {submitError && (
                <div className="p-3 bg-red-500/10 border border-red-500/20 text-red-400 text-xs rounded-xl font-medium">
                  {submitError}
                </div>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 disabled:opacity-50 text-xs font-bold rounded-xl transition-all duration-200 flex items-center justify-center gap-2 transform hover:scale-[1.01] active:scale-[0.99]"
              >
                {submitting ? (
                  <>
                    <Loader className="w-4 h-4 animate-spin" />
                    <span>Analyzing & Scrubbing...</span>
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="w-4 h-4" />
                    <span>Submit & Redact Incident</span>
                  </>
                )}
              </button>
            </form>
          </div>

          {/* Last submitted details (Verification Card) */}
          {lastSubmission && (
            <div className="p-6 bg-slate-900/60 border border-emerald-500/20 rounded-2xl shadow-xl space-y-4 animate-fadeIn">
              <div className="flex items-center gap-2 text-emerald-400 font-bold text-sm">
                <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                <span>Report Submitted</span>
              </div>
              
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="bg-slate-950 p-2.5 rounded-xl border border-slate-850">
                  <div className="text-[10px] text-slate-500 uppercase font-bold mb-1">Category</div>
                  <span className="font-bold text-blue-400">{lastSubmission.category.toUpperCase()}</span>
                  {!lastSubmission.category_confident && (
                    <div className="text-[10px] text-slate-500 mt-1">Our best guess. We couldn&apos;t tell from the description.</div>
                  )}
                </div>
                <div className="bg-slate-950 p-2.5 rounded-xl border border-slate-850">
                  <div className="text-[10px] text-slate-500 uppercase font-bold mb-1">Severity Level</div>
                  <span className="font-bold text-amber-400">{lastSubmission.severity} / 5</span>
                </div>
              </div>

              <div className="bg-slate-950 p-3 rounded-xl border border-slate-850">
                <div className="text-[10px] text-slate-500 uppercase font-bold mb-1">Redacted Narrative</div>
                <p className="text-[11px] leading-relaxed text-slate-300 font-mono italic">
                  "{lastSubmission.redacted_text}"
                </p>
              </div>

              {lastSubmission.timeline && (
                <div className="bg-slate-950 p-3 rounded-xl border border-slate-850 space-y-2">
                  <div className="text-[10px] text-slate-500 uppercase font-bold">Extracted Timeline</div>
                  <div className="grid grid-cols-2 gap-2 text-[10px]">
                    <div className="flex flex-col"><span className="text-slate-500">WHO</span><span className="font-semibold text-slate-300">{lastSubmission.timeline.who || "Unknown"}</span></div>
                    <div className="flex flex-col"><span className="text-slate-500">WHAT</span><span className="font-semibold text-slate-300">{lastSubmission.timeline.what || "Unknown"}</span></div>
                    <div className="flex flex-col"><span className="text-slate-500">WHERE</span><span className="font-semibold text-slate-300">{lastSubmission.timeline.where || "Unknown"}</span></div>
                    <div className="flex flex-col"><span className="text-slate-500">WHEN</span><span className="font-semibold text-slate-300">{lastSubmission.timeline.when || "Unknown"}</span></div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right Column: Feed of Incident Reports */}
        <div className="lg:col-span-7 space-y-4">
          <div className="p-6 bg-slate-900/40 backdrop-blur-xl border border-slate-800/80 rounded-2xl shadow-xl flex flex-col max-h-[700px]">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="text-lg font-black tracking-tight text-white flex items-center gap-1.5">
                  <FileText className="w-5 h-5 text-blue-400" />
                  <span>Public Safety Feed</span>
                </h2>
                <p className="text-[10px] text-slate-500 mt-0.5">
                  Explore anonymized crowdsourced incident alerts across Surat.
                </p>
              </div>

              {/* PDF report download overall count */}
              <span className="text-[10px] font-bold bg-slate-950 border border-slate-850 px-2.5 py-1 rounded-full text-slate-400 w-max">
                Showing {filteredIncidents.length}{hasMore ? "+" : ""}
              </span>
            </div>

            {/* Filter and Search controls */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 mb-4 bg-slate-950 p-2 rounded-xl border border-slate-850">
              <div className="relative flex items-center">
                <Search className="absolute left-3 w-3.5 h-3.5 text-slate-500" />
                <input
                  type="text"
                  placeholder="Search loaded reports..."
                  value={searchQuery}
                  onChange={e => setSearchQuery(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg pl-9 pr-3 py-1.5 text-xs text-white placeholder-slate-500 outline-none focus:border-slate-700"
                />
              </div>

              <div className="flex items-center gap-2">
                <Filter className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                <select
                  value={filterCategory}
                  onChange={e => setFilterCategory(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-800 rounded-lg px-2 py-1.5 text-xs text-slate-400 outline-none focus:border-slate-700 capitalize"
                >
                  <option value="all">All Categories</option>
                  {CATEGORIES.map(cat => (
                    <option key={cat} value={cat}>{cat.replace("-", " ")}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Incident List */}
            <div className="flex-1 overflow-y-auto space-y-3 pr-1">
              {loadingFeed ? (
                <div className="py-12 flex flex-col items-center justify-center gap-2 text-slate-500">
                  <Loader className="w-6 h-6 animate-spin text-blue-500" />
                  <span className="text-xs">Loading incident feed...</span>
                </div>
              ) : filteredIncidents.length === 0 ? (
                <div className="py-12 text-center text-slate-500 text-xs border border-dashed border-slate-800 rounded-xl bg-slate-950/20">
                  No incident reports found matching filter.
                </div>
              ) : (
                filteredIncidents.map((inc) => (
                  <div
                    key={inc.id}
                    className="p-4 bg-slate-950/50 hover:bg-slate-950 border border-slate-850 hover:border-slate-800 rounded-xl transition-all duration-200 relative group flex flex-col justify-between gap-3"
                  >
                    <div className="flex justify-between items-start gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[10px] font-black px-2.5 py-0.5 rounded-full bg-blue-600/10 text-blue-400 border border-blue-500/10 capitalize">
                          {inc.category}
                        </span>
                        <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border ${getSeverityColor(inc.severity)}`}>
                          Sev: {inc.severity}
                        </span>
                        <span className="text-[9px] font-bold text-slate-500 flex items-center gap-1">
                          <Clock className="w-2.5 h-2.5" />
                          {new Date(inc.occurred_at).toLocaleDateString()}
                        </span>
                      </div>

                      <div className="flex items-center gap-2 shrink-0">
                        {/* Upvote / Downvote buttons */}
                        <div className="flex items-center bg-slate-900 border border-slate-800 rounded-lg px-1.5 py-0.5">
                          <button
                            onClick={() => handleVote(inc.id, "upvote")}
                            aria-pressed={inc.my_vote === 1}
                            className={`text-[9px] font-bold hover:text-emerald-400 p-0.5 flex items-center gap-0.5 transition-colors ${inc.my_vote === 1 ? "text-emerald-400" : "text-slate-400"}`}
                            title="Upvote"
                          >
                            <ChevronUp className="w-3.5 h-3.5" />
                            <span>{inc.upvotes ?? 0}</span>
                          </button>
                          <div className="w-[1px] h-3 bg-slate-800 mx-1" />
                          <button
                            onClick={() => handleVote(inc.id, "downvote")}
                            aria-pressed={inc.my_vote === -1}
                            className={`text-[9px] font-bold hover:text-red-400 p-0.5 flex items-center gap-0.5 transition-colors ${inc.my_vote === -1 ? "text-red-400" : "text-slate-400"}`}
                            title="Downvote"
                          >
                            <ChevronDown className="w-3.5 h-3.5" />
                            <span>{inc.downvotes ?? 0}</span>
                          </button>
                        </div>

                        {/* Download PDF button */}
                        <button
                          onClick={() => downloadPdf(inc.id)}
                          disabled={pdfDownloadingId === inc.id}
                          className="text-[10px] font-bold text-slate-400 hover:text-white flex items-center gap-1 bg-slate-900 border border-slate-800 px-2 py-1 rounded hover:bg-slate-850 transition-colors disabled:opacity-50"
                        >
                          {pdfDownloadingId === inc.id ? (
                            <Loader className="w-3 h-3 animate-spin text-blue-400" />
                          ) : (
                            <Download className="w-3 h-3" />
                          )}
                          <span>PDF</span>
                        </button>
                      </div>
                    </div>

                    <p className="text-slate-300 text-xs leading-relaxed italic pr-2 font-mono">
                      "{inc.redacted_text}"
                    </p>

                    {/* Meta row */}
                    <div className="flex justify-between items-center border-t border-slate-850/60 pt-2.5 text-[10px] text-slate-500 font-semibold">
                      <div className="flex items-center gap-2">
                        {inc.anonymous ? (
                          <span className="flex items-center gap-1 text-[9px] text-amber-500/80 bg-amber-500/5 px-2 py-0.5 rounded border border-amber-500/10">
                            <UserX className="w-2.5 h-2.5" />
                            <span>Anonymous</span>
                          </span>
                        ) : (
                          <span className="flex items-center gap-1 text-[9px] text-emerald-500/80 bg-emerald-500/5 px-2 py-0.5 rounded border border-emerald-500/10">
                            <User className="w-2.5 h-2.5" />
                            <span>From an account</span>
                          </span>
                        )}
                        <span className="flex items-center gap-1 text-slate-400">
                          <MapPin className="w-3 h-3 text-slate-500" />
                          <span>{inc.lat.toFixed(3)}, {inc.lon.toFixed(3)}</span>
                        </span>
                      </div>

                      {/* Link to show on safety map */}
                      <Link
                        href={`/map?lat=${inc.lat}&lon=${inc.lon}`}
                        className="text-blue-500 hover:text-blue-400 text-[9px] flex items-center gap-0.5 font-bold hover:underline"
                      >
                        <Navigation className="w-2.5 h-2.5" />
                        <span>View Map</span>
                      </Link>
                    </div>

                    {/* NER Timeline visual badge row */}
                    {inc.timeline && (Object.values(inc.timeline).some(v => v !== "N/A")) && (
                      <div className="flex flex-wrap gap-1 border-t border-slate-850/60 pt-2">
                        {inc.timeline.who && inc.timeline.who !== "N/A" && (
                          <span className="text-[9px] bg-slate-900 border border-slate-800 text-slate-400 px-2 py-0.5 rounded">
                            Who: <b className="text-slate-200 font-semibold">{inc.timeline.who}</b>
                          </span>
                        )}
                        {inc.timeline.what && inc.timeline.what !== "N/A" && (
                          <span className="text-[9px] bg-slate-900 border border-slate-800 text-slate-400 px-2 py-0.5 rounded">
                            What: <b className="text-slate-200 font-semibold">{inc.timeline.what}</b>
                          </span>
                        )}
                        {inc.timeline.where && inc.timeline.where !== "N/A" && (
                          <span className="text-[9px] bg-slate-900 border border-slate-800 text-slate-400 px-2 py-0.5 rounded">
                            Where: <b className="text-slate-200 font-semibold">{inc.timeline.where}</b>
                          </span>
                        )}
                        {inc.timeline.when && inc.timeline.when !== "N/A" && (
                          <span className="text-[9px] bg-slate-900 border border-slate-800 text-slate-400 px-2 py-0.5 rounded">
                            When: <b className="text-slate-200 font-semibold">{inc.timeline.when}</b>
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                ))
              )}
              {hasMore && !loadingFeed && (
                <button
                  onClick={() => fetchIncidents(incidents[incidents.length - 1].id)}
                  className="w-full py-2 text-xs font-bold text-slate-400 hover:text-white bg-slate-900 border border-slate-800 rounded-xl transition-colors"
                >
                  Load older reports
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
