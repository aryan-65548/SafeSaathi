"use client";
import React, { useEffect } from "react";
import { useAuth } from "@/app/context/AuthContext";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { 
  MapPin, AlertOctagon, Scale, ShieldAlert, Users, 
  LogOut, Shield, Map, Compass, Radio, User, Loader
} from "lucide-react";

export default function DashboardPage() {
  const { user, loading, logout } = useAuth();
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

  const modules = [
    {
      title: "Safe Routes Navigation",
      desc: "Risk-aware route selection and live community safety heatmaps for Surat.",
      path: "/map",
      icon: Map,
      color: "from-emerald-500 to-teal-500",
      iconColor: "text-emerald-400",
      status: "Active",
      statusColor: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
    },
    {
      title: "Report Safety Incident",
      desc: "Anonymized, AI-powered text/voice reporting with PII auto-redaction.",
      path: "/report",
      icon: AlertOctagon,
      color: "from-amber-500 to-orange-500",
      iconColor: "text-amber-400",
      status: "Active",
      statusColor: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
    },
    {
      title: "Legal Aid Assistant",
      desc: "BNS/IPC section matching and plain-language assistance for FIR filing.",
      path: "/legal",
      icon: Scale,
      color: "from-blue-500 to-indigo-500",
      iconColor: "text-blue-400",
      status: "Active",
      statusColor: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
    },
    {
      title: "Harassment Detection",
      desc: "Toxicity detection model and gendered-harassment trend analytics.",
      path: "/harassment",
      icon: ShieldAlert,
      color: "from-purple-500 to-pink-500",
      iconColor: "text-purple-400",
      status: "Coming Soon",
      statusColor: "bg-purple-500/10 text-purple-400 border-purple-500/20",
    },
    {
      title: "NGO & Community Hub",
      desc: "Privacy-preserving hotspot trends and verified responder coordination.",
      path: "/community",
      icon: Users,
      color: "from-cyan-500 to-sky-500",
      iconColor: "text-cyan-400",
      status: "Coming Soon",
      statusColor: "bg-cyan-500/10 text-cyan-400 border-cyan-500/20",
    },
  ];

  return (
    <div className="relative min-h-screen bg-[#070a13] text-white font-sans">
      {/* Background Decorative Glows */}
      <div className="absolute top-[-10%] left-[-15%] w-[60%] h-[60%] rounded-full bg-blue-600/5 blur-[130px] pointer-events-none" />
      <div className="absolute bottom-[-10%] right-[-15%] w-[60%] h-[60%] rounded-full bg-indigo-600/5 blur-[130px] pointer-events-none" />

      {/* Main Header / Navigation bar */}
      <header className="sticky top-0 z-50 border-b border-slate-900 bg-slate-950/80 backdrop-blur-md px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400">
            <Shield className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-black tracking-tight bg-gradient-to-r from-blue-400 to-indigo-400 bg-clip-text text-transparent">
              SafeSaathi
            </h1>
            <p className="text-[10px] text-slate-500 font-semibold tracking-wider uppercase">Surat, India</p>
          </div>
        </div>

        {user && (
          <div className="flex items-center gap-4">
            <div className="hidden sm:flex items-center gap-2.5 px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-800/80">
              <User className="w-4 h-4 text-slate-500" />
              <div className="text-left">
                <div className="text-xs font-semibold text-slate-300 leading-tight">{user.email}</div>
                <div className="text-[9px] font-bold text-slate-500 uppercase tracking-widest leading-none">
                  {user.role}
                </div>
              </div>
            </div>
            <button
              onClick={logout}
              className="flex items-center gap-2 px-3 py-2 bg-slate-900 hover:bg-red-950/20 border border-slate-800 hover:border-red-900/40 text-slate-400 hover:text-red-400 text-xs font-bold rounded-xl transition-all"
            >
              <LogOut className="w-4 h-4" />
              <span className="hidden sm:inline">Sign Out</span>
            </button>
          </div>
        )}
      </header>

      {/* Main container */}
      <main className="max-w-6xl mx-auto px-6 py-12">
        {/* Welcome Section */}
        <div className="mb-12 text-center sm:text-left">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-xs font-semibold mb-3">
            <Compass className="w-3.5 h-3.5" />
            <span>Personal Protection Portal</span>
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white mb-2">
            Welcome to SafeSaathi
          </h2>
          <p className="text-slate-400 max-w-xl text-sm sm:text-base">
            Select a security micro-service module below to access safety features, navigate Surat securely, or report local threats.
          </p>
        </div>

        {/* Modules Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {modules.map((m, i) => {
            const IconComponent = m.icon;
            return (
              <Link
                href={m.path}
                key={i}
                className="group relative flex flex-col justify-between p-6 bg-slate-900/40 border border-slate-800/80 rounded-2xl transition-all duration-300 hover:border-slate-700/80 hover:bg-slate-900/60 shadow-xl hover:shadow-2xl hover:-translate-y-1 overflow-hidden"
              >
                {/* Visual card hover gradient */}
                <div className={`absolute top-0 right-0 w-24 h-24 bg-gradient-to-br ${m.color} opacity-[0.02] group-hover:opacity-[0.06] blur-2xl transition-opacity rounded-full`} />

                <div>
                  <div className="flex items-center justify-between mb-5">
                    <div className={`p-3 rounded-xl bg-slate-950/60 border border-slate-800 ${m.iconColor} transition-transform group-hover:scale-110 duration-300`}>
                      <IconComponent className="w-6 h-6" />
                    </div>
                    <span className={`text-[10px] font-bold px-2.5 py-1 rounded-full border ${m.statusColor}`}>
                      {m.status}
                    </span>
                  </div>

                  <h3 className="text-lg font-bold text-white mb-2 group-hover:text-blue-400 transition-colors">
                    {m.title}
                  </h3>
                  <p className="text-xs text-slate-400 leading-relaxed mb-6">
                    {m.desc}
                  </p>
                </div>

                <div className="flex items-center gap-1.5 text-xs text-slate-500 font-semibold group-hover:text-blue-400 transition-colors">
                  <span>Enter Module</span>
                  <span className="transform translate-x-0 group-hover:translate-x-1 transition-transform">→</span>
                </div>
              </Link>
            );
          })}
        </div>
      </main>
    </div>
  );
}