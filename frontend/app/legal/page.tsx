"use client";
import React, { useEffect, useState, useRef } from "react";
import { useAuth } from "@/app/context/AuthContext";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { 
  Scale, ArrowLeft, Cpu, Loader, Send, Bot, User, 
  Trash2, ShieldCheck, ExternalLink, HelpCircle 
} from "lucide-react";

interface Message {
  role: "user" | "assistant";
  content: string;
}

interface Citation {
  section_code: string;
  formerly: string | null;
  title: string;
  summary: string;
  content: string;
  source: string;
  category: string;
}

interface Helpline {
  name: string;
  number: string;
}

const HELPLINES: Helpline[] = [
  { name: "Emergency", number: "112" },
  { name: "Women's helpline", number: "181" }
];

const LEGAL_API = process.env.NEXT_PUBLIC_LEGAL_API || "http://localhost:8004";

export default function LegalPage() {
  const { user, loading, apiFetch } = useAuth();
  const router = useRouter();

  // Chat States
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [citations, setCitations] = useState<Citation[]>([]);
  const [helplines, setHelplines] = useState<Helpline[]>(HELPLINES);
  const [urgent, setUrgent] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Suggestions for quick entry
  const suggestions = [
    "Someone keeps following and messaging me. Is that a crime?",
    "My supervisor is harassing me at work, what POSH Act rules apply?",
    "My husband hits me. What can I do?",
    "The police refused to take my complaint. What can I do?"
  ];

  // Auth Guard
  useEffect(() => {
    if (!loading && !user) {
      router.push("/login");
    }
  }, [user, loading, router]);

  // Scroll to bottom
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, sending]);

  const handleSend = async (textToSend: string) => {
    if (!textToSend.trim() || sending) return;

    const userMessage: Message = { role: "user", content: textToSend };
    setMessages(prev => [...prev, userMessage]);
    setInput("");
    setSending(true);
    setError("");

    try {
      const res = await apiFetch(`${LEGAL_API}/legal/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: textToSend,
          history: messages.slice(-10)
        })
      });

      if (!res.ok) {
        const problem = await res.json().catch(() => null);
        throw new Error(
          typeof problem?.detail === "string" ? problem.detail
            : res.status === 422 ? "That message is too long. Please shorten it."
            : "The legal assistant isn't available right now. In danger, call 112."
        );
      }

      const data = await res.json();
      setMessages(prev => [...prev, { role: "assistant", content: data.answer }]);
      setCitations(data.citations);
      setHelplines(data.helplines);
      setUrgent(Boolean(data.urgent));
    } catch (err: any) {
      console.error(err);
      setError(err.message || "An unexpected error occurred while communicating with the Legal assistant.");
    } finally {
      setSending(false);
    }
  };

  const handleClearChat = () => {
    setMessages([]);
    setCitations([]);
    setHelplines(HELPLINES);
    setUrgent(false);
    setError("");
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
      {/* Background Glows */}
      <div className="absolute top-[-10%] left-[-10%] w-[50%] h-[50%] rounded-full bg-blue-500/5 blur-[120px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-10%] w-[50%] h-[50%] rounded-full bg-indigo-500/5 blur-[120px] pointer-events-none" />

      {/* Header */}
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
          <span>SafeSaathi Legal Assistant</span>
        </div>
      </div>

      {/* Main Grid Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch z-10 max-w-7xl w-full mx-auto flex-1">
        {/* Chat Thread Column */}
        <div className="lg:col-span-8 flex flex-col bg-slate-900/40 backdrop-blur-xl border border-slate-800/80 rounded-2xl shadow-xl overflow-hidden min-h-[600px] max-h-[800px]">
          {/* Chat Window Header */}
          <div className="p-4 bg-slate-950/40 border-b border-slate-800/60 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Scale className="w-5 h-5 text-blue-400" />
              <div>
                <h2 className="text-sm font-black text-white">SafeSaathi Legal Assistant</h2>
                <p className="text-[10px] text-slate-500 font-bold">Ask about BNS/IPC clauses, workplace harassment, or filing help</p>
              </div>
            </div>
            {messages.length > 0 && (
              <button
                onClick={handleClearChat}
                className="text-[10px] font-bold text-slate-400 hover:text-red-400 flex items-center gap-1 bg-slate-900 border border-slate-800 px-2.5 py-1.5 rounded-lg transition-colors"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Clear Chat</span>
              </button>
            )}
          </div>

          {/* Messages Stream */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 min-h-[300px]">
            {messages.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-center p-6 space-y-6">
                <div className="p-4 rounded-full bg-blue-500/5 border border-blue-500/10 text-blue-400">
                  <Scale className="w-10 h-10" />
                </div>
                <div className="max-w-md">
                  <h3 className="text-base font-bold text-white mb-2">What happened?</h3>
                  <p className="text-xs text-slate-400 leading-relaxed mb-6">
                    Explain it in simple words. You will see the laws that may apply and what to do next. Messages may be processed by an AI service (Groq), so leave out names and addresses.
                  </p>
                </div>

                {/* Suggestions Grid */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full max-w-xl text-left">
                  {suggestions.map((s, idx) => (
                    <button
                      key={idx}
                      onClick={() => handleSend(s)}
                      className="p-3 bg-slate-950/40 hover:bg-slate-950 border border-slate-850 hover:border-slate-700 rounded-xl text-left transition-all duration-200 group flex items-start gap-2.5"
                    >
                      <HelpCircle className="w-4 h-4 text-blue-500 group-hover:text-blue-400 shrink-0 mt-0.5" />
                      <span className="text-[11px] font-semibold text-slate-300 group-hover:text-white leading-normal">
                        {s}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((m, i) => (
                <div
                  key={i}
                  className={`flex gap-3 max-w-[85%] ${
                    m.role === "user" ? "ml-auto flex-row-reverse" : "mr-auto"
                  }`}
                >
                  <div className={`p-2.5 rounded-xl shrink-0 h-max ${
                    m.role === "user" 
                      ? "bg-blue-600/10 border border-blue-500/20 text-blue-400"
                      : "bg-slate-950 border border-slate-800 text-slate-300"
                  }`}>
                    {m.role === "user" ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
                  </div>

                  <div className={`p-3.5 rounded-2xl text-xs leading-relaxed ${
                    m.role === "user"
                      ? "bg-blue-600/20 border border-blue-500/20 text-white rounded-tr-none"
                      : "bg-slate-950/60 border border-slate-850 text-slate-200 rounded-tl-none font-sans whitespace-pre-line"
                  }`}>
                    {m.content}
                  </div>
                </div>
              ))
            )}

            {sending && (
              <div className="flex gap-3 max-w-[80%] mr-auto items-center">
                <div className="p-2.5 rounded-xl bg-slate-950 border border-slate-800 text-slate-300">
                  <Bot className="w-4 h-4" />
                </div>
                <div className="flex items-center gap-2 p-3 bg-slate-950/30 border border-slate-850 rounded-2xl rounded-tl-none text-xs text-slate-500 font-bold">
                  <Loader className="w-3.5 h-3.5 animate-spin text-blue-500" />
                  <span>Looking up the law...</span>
                </div>
              </div>
            )}

            {error && (
              <div className="p-3 bg-red-500/10 border border-red-500/20 text-red-400 text-xs font-semibold rounded-xl text-center">
                {error}
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Helplines: always one tap away */}
          <div
            role={urgent ? "alert" : undefined}
            className={`px-4 pt-3 border-t flex flex-wrap items-center gap-2 text-[11px] font-bold ${
              urgent ? "bg-red-500/15 border-red-500/40 text-red-200 pb-1" : "bg-slate-950/40 border-slate-800/60 text-slate-400"
            }`}
          >
            <span>{urgent ? "Get help now:" : "In danger?"}</span>
            {helplines.map(h => (
              <a
                key={h.number}
                href={`tel:${h.number}`}
                className={`px-2.5 py-1 rounded-full border ${
                  urgent ? "bg-red-600 border-red-500 text-white" : "border-slate-700 text-slate-300 hover:text-white"
                }`}
              >
                {h.number} · {h.name}
              </a>
            ))}
          </div>

          {/* Form Input */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend(input);
            }}
            className="p-4 pt-2 bg-slate-950/40 flex items-center gap-2"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={sending}
              placeholder="Ask about your rights, or tell me what happened..."
              aria-label="Your question"
              maxLength={2000}
              className="flex-1 px-4 py-3 bg-slate-950 border border-slate-800 rounded-xl text-xs text-white placeholder-slate-500 outline-none focus:border-blue-500 transition-all"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="p-3 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-900 disabled:text-slate-600 border border-blue-500/10 rounded-xl transition-colors shrink-0"
            >
              <Send className="w-4 h-4 text-white" />
            </button>
          </form>
        </div>

        {/* Retrieved Citations Panel */}
        <div className="lg:col-span-4 bg-slate-900/40 backdrop-blur-xl border border-slate-800/80 rounded-2xl shadow-xl p-5 flex flex-col max-h-[800px] overflow-hidden">
          <div className="flex items-center gap-2 border-b border-slate-800/60 pb-3 mb-4 shrink-0">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <h3 className="text-sm font-black text-white">Laws That May Apply</h3>
          </div>

          {citations.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center text-center p-4 border border-dashed border-slate-850 rounded-xl bg-slate-950/20">
              <Scale className="w-8 h-8 text-slate-700 mb-2.5" />
              <p className="text-[10px] text-slate-500 leading-normal font-bold">
                {messages.length ? "No law here matches that question." : "Laws related to your question appear here."}
              </p>
            </div>
          ) : (
            <div className="flex-1 overflow-y-auto space-y-4 pr-1">
              <div className="text-[9px] font-bold text-slate-500 tracking-wider uppercase mb-1">
                Closest matches first. Not legal advice.
              </div>
              {citations.map((cit, idx) => (
                <div
                  key={idx}
                  className="p-3.5 bg-slate-950/60 border border-slate-850 hover:border-slate-800 rounded-xl space-y-2 transition-all relative overflow-hidden"
                >
                  {/* Category Pill */}
                  <div className="flex justify-between items-center gap-1">
                    <span className="text-[9px] font-black px-2 py-0.5 rounded-full bg-blue-600/10 text-blue-400 border border-blue-500/10 capitalize">
                      {cit.category}
                    </span>
                  </div>

                  <h4 className="text-[11px] font-black text-white group-hover:text-blue-400 transition-colors">
                    {cit.section_code}
                    {cit.formerly && <span className="font-semibold text-slate-500"> (was {cit.formerly})</span>}
                  </h4>
                  <div className="text-[10px] font-bold text-slate-300 leading-snug">
                    {cit.title}
                  </div>
                  <p className="text-[10px] text-slate-300 leading-relaxed">{cit.summary}</p>
                  <details className="text-[10px] text-slate-500 leading-relaxed">
                    <summary className="cursor-pointer font-bold hover:text-slate-300">Wording of the law</summary>
                    <p className="pt-1.5">{cit.content}</p>
                  </details>
                  <div className="flex items-center gap-1 text-[8px] text-slate-500 font-bold uppercase tracking-wider">
                    <span>Source: {cit.source}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
