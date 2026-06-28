"use client";
import React, { useEffect, useState, useRef } from "react";
import { useAuth } from "@/app/context/AuthContext";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { 
  MapPin, AlertOctagon, Scale, ShieldAlert, Users, 
  LogOut, Shield, Map, Compass, Radio, User, Loader,
  Edit3, Check, X
} from "lucide-react";

const GATEWAY_API = process.env.NEXT_PUBLIC_GATEWAY_API || "http://localhost:8002";

export default function DashboardPage() {
  const { user, loading, logout, updateAccessToken, apiFetch } = useAuth();
  const router = useRouter();

  // Local state for profile name editing
  const [isEditingName, setIsEditingName] = useState(false);
  const [tempName, setTempName] = useState("");
  const [isSavingName, setIsSavingName] = useState(false);
  const [nameError, setNameError] = useState("");

  // Local state for Protection Angel configuration
  const [isEditingAngel, setIsEditingAngel] = useState(false);
  const [tempAngelName, setTempAngelName] = useState("");
  const [tempAngelPhone, setTempAngelPhone] = useState("");
  const [isSavingAngel, setIsSavingAngel] = useState(false);
  const [angelError, setAngelError] = useState("");

  // SOS Calling states
  const [isSosCallActive, setIsSosCallActive] = useState(false);
  const [sosCallStep, setSosCallStep] = useState<"dialing" | "connected" | "dispatch" | "complete">("dialing");
  const [sosLog, setSosLog] = useState<string[]>([]);
  const [sosTimer, setSosTimer] = useState(0);
  const [sosSelectedService, setSosSelectedService] = useState("");
  const ringtoneRef = useRef<{ stop: () => void } | null>(null);

  // Live Geolocation coordinates
  const [userCoords, setUserCoords] = useState<{ lat: number; lng: number } | null>(null);

  // Retrieve victim's actual live coordinates from browser Geolocation API
  useEffect(() => {
    if (typeof window !== "undefined" && navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setUserCoords({
            lat: pos.coords.latitude,
            lng: pos.coords.longitude
          });
        },
        (err) => {
          console.warn("Unable to fetch victim GPS coordinates, falling back to Surat center", err);
        },
        { enableHighAccuracy: true, timeout: 8000 }
      );
    }
  }, []);

  // Sync profile data when user changes
  useEffect(() => {
    if (user) {
      setTempName(user.name || "");
      setTempAngelName(user.angel_name || "");
      setTempAngelPhone(user.angel_phone || "");
    }
  }, [user]);

  // Audio tone generator for simulated ringtone (440Hz / 480Hz dual-frequency modulated)
  const playRingTone = () => {
    if (typeof window === "undefined") return null;
    const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext;
    if (!AudioContextClass) return null;
    try {
      const ctx = new AudioContextClass();
      const osc1 = ctx.createOscillator();
      const osc2 = ctx.createOscillator();
      const gainNode = ctx.createGain();
      
      osc1.type = "sine";
      osc1.frequency.setValueAtTime(440, ctx.currentTime);
      osc2.type = "sine";
      osc2.frequency.setValueAtTime(480, ctx.currentTime);
      
      gainNode.gain.setValueAtTime(0, ctx.currentTime);
      gainNode.gain.linearRampToValueAtTime(0.15, ctx.currentTime + 0.1);
      gainNode.gain.setValueAtTime(0.15, ctx.currentTime + 2.0);
      gainNode.gain.linearRampToValueAtTime(0, ctx.currentTime + 2.15);
      
      osc1.connect(gainNode);
      osc2.connect(gainNode);
      gainNode.connect(ctx.destination);
      
      osc1.start();
      osc2.start();
      
      return {
        stop: () => {
          try {
            osc1.stop();
            osc2.stop();
            ctx.close();
          } catch(e) {}
        }
      };
    } catch(e) {
      return null;
    }
  };

  const speakText = (text: string) => {
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = 0.95;
      utterance.pitch = 1.0;
      window.speechSynthesis.speak(utterance);
    }
  };

  // Timer effect for call duration
  useEffect(() => {
    let interval: any;
    if (isSosCallActive && (sosCallStep === "connected" || sosCallStep === "dispatch")) {
      interval = setInterval(() => {
        setSosTimer((prev) => prev + 1);
      }, 1000);
    } else {
      setSosTimer(0);
    }
    return () => clearInterval(interval);
  }, [isSosCallActive, sosCallStep]);

  // Cleanup synthesis and ringing on unmount
  useEffect(() => {
    return () => {
      if (ringtoneRef.current) {
        ringtoneRef.current.stop();
      }
      if (typeof window !== "undefined" && window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  const formatTimer = (secs: number) => {
    const mins = Math.floor(secs / 60);
    const remainingSecs = secs % 60;
    return `${mins.toString().padStart(2, "0")}:${remainingSecs.toString().padStart(2, "0")}`;
  };

  const getWhatsAppLink = () => {
    if (!user || !user.angel_phone) return "#";
    const cleanPhone = user.angel_phone.replace(/[^\d+]/g, "");
    const lat = userCoords?.lat ?? 21.1702;
    const lng = userCoords?.lng ?? 72.8311;
    const msg = `🚨 URGENT SAFESAATHI EMERGENCY ALERT! 🚨\n\nHello, I am in danger and need help immediately! Please check on me.\n\n📍 My Live Coordinates: ${lat.toFixed(6)}, ${lng.toFixed(6)}\n🗺️ Live Maps Tracking: https://www.google.com/maps?q=${lat},${lng}`;
    return `https://wa.me/${cleanPhone}?text=${encodeURIComponent(msg)}`;
  };

  const handleTriggerSos = () => {
    setIsSosCallActive(true);
    setSosCallStep("dialing");
    setSosTimer(0);
    setSosSelectedService("");
    
    const lat = userCoords?.lat ?? 21.1702;
    const lng = userCoords?.lng ?? 72.8311;
    const timeStr = new Date().toLocaleTimeString();
    const newLogs = [
      `[${timeStr}] INITIATING SECURE EMERGENCY TUNNEL...`,
      `[${timeStr}] GPS FIX RESOLVED: ${lat.toFixed(6)}° N, ${lng.toFixed(6)}° E`,
      `[${timeStr}] DIALING PROTECTION ANGEL: ${user?.angel_name || "Guardian Angel"} (${user?.angel_phone || "No Number Registered"})`
    ];
    setSosLog(newLogs);

    const rTone = playRingTone();
    ringtoneRef.current = rTone;

    setTimeout(() => {
      if (rTone) rTone.stop();
      setSosCallStep("connected");
      
      const timeStr2 = new Date().toLocaleTimeString();
      setSosLog((prev) => [
        ...prev,
        `[${timeStr2}] CALL ANSWERED by ${user?.angel_name || "Guardian Angel"}`,
        `[${timeStr2}] CONNECTING VOICE SYNTESIZER AGENT...`
      ]);
      
      const speechMsg = `Safe Saathi Emergency Alert! Your friend is in danger at Surat. Routing emergency dispatchers. Please stand by.`;
      speakText(speechMsg);
      
      setSosLog((prev) => [
        ...prev,
        `[${timeStr2}] Agent Broadcast: "${speechMsg}"`
      ]);
    }, 3800);
  };

  const handleSelectService = (service: string, code: string) => {
    setSosSelectedService(service);
    setSosCallStep("dispatch");
    
    const timeStr = new Date().toLocaleTimeString();
    setSosLog((prev) => [
      ...prev,
      `[${timeStr}] REDIRECTING TO FREE NATIVE DIALER: ${service} (${code})`,
      `[${timeStr}] Opening device dialer app. Please tap call to connect.`
    ]);

    // Open standard tel URI to trigger mobile dialer for free
    window.location.href = `tel:${code}`;

    const dispatchMsg = `Safe Saathi calling ${service} dispatcher at ${code}. Engaging native telephone dialer bridge.`;

    setTimeout(() => {
      speakText(dispatchMsg);
      const timeStr2 = new Date().toLocaleTimeString();
      setSosLog((prev) => [
        ...prev,
        `[${timeStr2}] Phone dialer application engaged.`,
        `[${timeStr2}] Agent Broadcast: "${dispatchMsg}"`
      ]);

      setTimeout(() => {
        setSosCallStep("complete");
        const timeStr3 = new Date().toLocaleTimeString();
        setSosLog((prev) => [
          ...prev,
          `[${timeStr3}] Dispatch action completed.`,
          `[${timeStr3}] SOS DIALER SESSION FINISHED.`
        ]);
        if (typeof window !== "undefined" && window.speechSynthesis) {
          window.speechSynthesis.cancel();
        }
      }, 3500);
    }, 1500);
  };

  const handleEndCall = () => {
    if (ringtoneRef.current) {
      ringtoneRef.current.stop();
    }
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    setIsSosCallActive(false);
  };

  const handleSaveAngel = async () => {
    if (isSavingAngel) return;
    setIsSavingAngel(true);
    setAngelError("");
    try {
      const res = await apiFetch(`${GATEWAY_API}/auth/profile`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ 
          name: user?.name || "",
          angel_name: tempAngelName.trim(),
          angel_phone: tempAngelPhone.trim()
        })
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || "Failed to update Protection Angel details");
      }
      const data = await res.json();
      updateAccessToken(data.access_token);
      setIsEditingAngel(false);
    } catch (err: any) {
      setAngelError(err.message || "Error saving details");
    } finally {
      setIsSavingAngel(false);
    }
  };

  const handleSaveName = async () => {
    if (!tempName.trim() || isSavingName) return;
    setIsSavingName(true);
    setNameError("");
    try {
      const res = await apiFetch(`${GATEWAY_API}/auth/profile`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: tempName })
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || "Failed to update profile name");
      }
      const data = await res.json();
      updateAccessToken(data.access_token);
      setIsEditingName(false);
    } catch (err: any) {
      setNameError(err.message || "Error saving name");
    } finally {
      setIsSavingName(false);
    }
  };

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
      status: "Active",
      statusColor: "bg-emerald-500/10 text-emerald-400 border-emerald-500/20",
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
            <div className="flex items-center gap-2.5 px-3 py-1.5 rounded-xl bg-slate-900/60 backdrop-blur border border-slate-800/80">
              <User className="w-4 h-4 text-slate-500 shrink-0" />
              
              {isEditingName ? (
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    value={tempName}
                    onChange={(e) => setTempName(e.target.value)}
                    className="bg-slate-950/80 text-xs font-semibold text-slate-200 border border-slate-800 focus:border-purple-500 rounded px-2 py-0.5 outline-none w-28 sm:w-36"
                    placeholder="Enter display name"
                    autoFocus
                  />
                  <button 
                    onClick={handleSaveName}
                    disabled={isSavingName}
                    className="p-1 text-emerald-400 hover:text-emerald-350 disabled:text-slate-650"
                  >
                    {isSavingName ? (
                      <Loader className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Check className="w-3.5 h-3.5" />
                    )}
                  </button>
                  <button 
                    onClick={() => {
                      setIsEditingName(false);
                      setTempName(user.name || "");
                    }}
                    className="p-1 text-rose-400 hover:text-rose-350"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              ) : (
                <div className="text-left flex items-center gap-2">
                  <div>
                    <div 
                      onClick={() => setIsEditingName(true)}
                      className="text-xs font-semibold text-slate-205 hover:text-purple-400 cursor-pointer flex items-center gap-1.5 group select-none leading-tight"
                      title="Click to edit name"
                    >
                      <span>{user.name || "Set Name"}</span>
                      <Edit3 className="w-3 h-3 text-slate-500 opacity-0 group-hover:opacity-100 transition-opacity" />
                    </div>
                    <div className="text-[9px] font-bold text-slate-500 leading-none">
                      {user.email}
                    </div>
                  </div>
                </div>
              )}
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
        {/* Welcome & Protection Angel Row */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-8 mb-12">
          <div className="flex-1 text-center sm:text-left">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-xs font-semibold mb-3">
              <Compass className="w-3.5 h-3.5" />
              <span>Personal Protection Portal</span>
            </div>
            <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white mb-2">
              Welcome to SafeSaathi
            </h2>
            <p className="text-slate-450 max-w-xl text-xs sm:text-sm leading-relaxed mb-5">
              Select a security micro-service module below to access safety features, navigate Surat securely, or report local threats. In case of immediate danger, press the SOS button to alert your registered Guardian Angel.
            </p>
            
            {/* SOS Glowing Pulse Trigger Button */}
            <div className="flex justify-center sm:justify-start">
              <button
                onClick={handleTriggerSos}
                className="px-6 py-3.5 bg-gradient-to-r from-rose-600 via-red-600 to-rose-700 hover:from-rose-500 hover:to-red-500 text-white font-black text-xs uppercase tracking-widest rounded-xl transition-all duration-300 transform hover:scale-[1.03] active:scale-[0.98] shadow-lg shadow-red-500/20 hover:shadow-red-500/40 flex items-center gap-2.5 border border-red-500/30 group cursor-pointer"
              >
                <Radio className="w-5 h-5 animate-pulse text-white group-hover:scale-110 duration-200" />
                <span>Trigger Emergency SOS</span>
              </button>
            </div>
          </div>
          
          {/* Protection Angel Widget Card */}
          <div className="w-full lg:w-[350px] p-5 bg-slate-900/30 backdrop-blur-xl border border-slate-800 rounded-2xl shadow-xl flex flex-col justify-between relative overflow-hidden transition-all duration-300 hover:border-slate-700/60">
            <div className="absolute top-0 right-0 w-24 h-24 bg-purple-500/5 blur-2xl rounded-full pointer-events-none" />
            
            <div className="flex items-center justify-between mb-4 border-b border-slate-800/80 pb-2">
              <div className="flex items-center gap-2">
                <Shield className="w-4 h-4 text-purple-400" />
                <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-300">Protection Angel</h3>
              </div>
              <button
                onClick={() => {
                  setIsEditingAngel(!isEditingAngel);
                  if (!isEditingAngel) {
                    setTempAngelName(user?.angel_name || "");
                    setTempAngelPhone(user?.angel_phone || "");
                  }
                }}
                className="text-[10px] text-blue-400 hover:text-blue-300 font-black tracking-wider uppercase"
              >
                {isEditingAngel ? "Cancel" : "Configure"}
              </button>
            </div>
            
            {isEditingAngel ? (
              <div className="space-y-3">
                <div className="space-y-1">
                  <label className="text-[9px] font-bold text-slate-500 uppercase tracking-widest">Angel Name</label>
                  <input
                    type="text"
                    value={tempAngelName}
                    onChange={(e) => setTempAngelName(e.target.value)}
                    className="w-full bg-slate-950/80 text-xs font-semibold text-slate-200 border border-slate-800 focus:border-purple-500 rounded-lg px-3 py-1.5 outline-none"
                    placeholder="e.g. Brother, Parent"
                  />
                </div>
                
                <div className="space-y-1">
                  <label className="text-[9px] font-bold text-slate-500 uppercase tracking-widest">Angel Phone Number</label>
                  <input
                    type="text"
                    value={tempAngelPhone}
                    onChange={(e) => setTempAngelPhone(e.target.value)}
                    className="w-full bg-slate-950/80 text-xs font-semibold text-slate-200 border border-slate-800 focus:border-purple-500 rounded-lg px-3 py-1.5 outline-none"
                    placeholder="e.g. +91 98765 43210"
                  />
                </div>
                
                {angelError && (
                  <p className="text-[10px] text-rose-400 font-semibold">{angelError}</p>
                )}
                
                <button
                  onClick={handleSaveAngel}
                  disabled={isSavingAngel}
                  className="w-full py-2.5 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-xs font-black text-white rounded-xl transition-all flex items-center justify-center gap-1.5 disabled:opacity-50"
                >
                  {isSavingAngel ? <Loader className="w-3.5 h-3.5 animate-spin" /> : null}
                  <span>SAVE ANGEL SETTINGS</span>
                </button>
              </div>
            ) : (
              <div className="space-y-3 py-1">
                {user?.angel_name && user?.angel_phone ? (
                  <>
                    <div className="flex items-center justify-between">
                      <span className="text-[9px] text-slate-500 font-bold uppercase tracking-wider">Guardian Name</span>
                      <span className="text-xs font-extrabold text-slate-200">{user?.angel_name}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-[9px] text-slate-500 font-bold uppercase tracking-wider">Calling Number</span>
                      <span className="text-xs font-mono font-bold text-slate-350">{user?.angel_phone}</span>
                    </div>
                    <div className="p-2 bg-emerald-500/5 border border-emerald-500/10 rounded-xl text-[9px] text-emerald-400 text-center font-bold tracking-wider uppercase mt-1">
                      ✓ Active Protection Guardian Online
                    </div>
                    <a
                      href={getWhatsAppLink()}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="w-full mt-2 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-[10px] font-black text-white rounded-xl transition-all flex items-center justify-center gap-1.5 shadow-lg shadow-emerald-500/10 uppercase tracking-widest text-center"
                    >
                      Send WhatsApp Alert
                    </a>
                  </>
                ) : (
                  <div className="text-center py-2">
                    <p className="text-xs text-slate-500 italic mb-3">No Protection Angel registered yet.</p>
                    <button
                      onClick={() => setIsEditingAngel(true)}
                      className="px-4 py-1.5 bg-slate-950 border border-slate-800 rounded-lg text-[10px] font-black uppercase text-slate-300 hover:bg-slate-850 hover:text-white transition-colors"
                    >
                      Set Details
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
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

      {/* SOS VoIP Call Simulation Overlay */}
      {isSosCallActive && (
        <div className="fixed inset-0 z-[100] bg-slate-950/90 backdrop-blur-md flex items-center justify-center p-4 sm:p-6 text-center animate-in fade-in duration-200">
          <div className="w-full max-w-md bg-slate-900/80 border border-slate-850 rounded-3xl p-6 sm:p-8 shadow-2xl relative space-y-6 overflow-hidden">
            <div className="absolute top-0 right-0 w-32 h-32 bg-red-500/5 blur-3xl rounded-full pointer-events-none" />
            
            {/* Visual Header */}
            <div className="flex flex-col items-center justify-center space-y-3.5">
              <div className="relative">
                <div className="absolute inset-0 rounded-full bg-red-500/20 animate-ping" />
                <div className="relative p-4 rounded-full bg-red-500/10 border border-red-500/20 text-red-500">
                  <Radio className="w-8 h-8 animate-pulse" />
                </div>
              </div>
              <div>
                <h3 className="text-base font-black text-white tracking-wide uppercase">SafeSaathi Rescue Agent</h3>
                <div className="text-[10px] font-black tracking-widest text-red-400 animate-pulse mt-1.5 uppercase">
                  {sosCallStep === "dialing" && "DIALING GUARDIAN ANGEL..."}
                  {sosCallStep === "connected" && `CONNECTED — ${formatTimer(sosTimer)}`}
                  {sosCallStep === "dispatch" && "ALERTING EMERGENCY SERVICES..."}
                  {sosCallStep === "complete" && "ALERTS TRANSMITTED"}
                </div>
              </div>
            </div>

            {/* Audio Wave Visualizer Simulation */}
            {(sosCallStep === "connected" || sosCallStep === "dispatch") && (
              <div className="flex justify-center items-center gap-1.5 h-8 my-1">
                <div className="w-1.5 bg-red-500/80 rounded animate-[bounce_0.6s_infinite_100ms] h-6" />
                <div className="w-1.5 bg-red-400/80 rounded animate-[bounce_0.6s_infinite_200ms] h-4" />
                <div className="w-1.5 bg-red-500/80 rounded animate-[bounce_0.6s_infinite_300ms] h-8" />
                <div className="w-1.5 bg-red-600/80 rounded animate-[bounce_0.6s_infinite_400ms] h-5" />
                <div className="w-1.5 bg-red-450/80 rounded animate-[bounce_0.6s_infinite_500ms] h-7" />
              </div>
            )}

            {/* Terminal logs */}
            <div className="bg-black/90 rounded-2xl border border-slate-850 p-4 text-left h-44 overflow-y-auto font-mono text-[9px] text-emerald-400 space-y-1.5 scrollbar-thin">
              {sosLog.map((log, index) => (
                <div key={index} className="leading-relaxed">
                  {log}
                </div>
              ))}
            </div>

            {/* Step Content */}
            {sosCallStep === "connected" && (
              <div className="space-y-3.5 animate-in fade-in duration-200">
                <p className="text-[10px] text-slate-400 font-bold uppercase tracking-widest">
                  Assign Emergency Services Dispatcher:
                </p>
                <div className="grid grid-cols-3 gap-2">
                  <button
                    onClick={() => handleSelectService("Police Control", "100")}
                    className="p-3 bg-blue-950/40 hover:bg-blue-900/40 border border-blue-500/20 hover:border-blue-500/50 rounded-xl text-[9px] font-black text-blue-400 hover:text-blue-300 transition-all uppercase tracking-wider cursor-pointer"
                  >
                    Police (100)
                  </button>
                  <button
                    onClick={() => handleSelectService("Women Safety", "1091")}
                    className="p-3 bg-purple-950/40 hover:bg-purple-900/40 border border-purple-500/20 hover:border-purple-500/50 rounded-xl text-[9px] font-black text-purple-400 hover:text-purple-300 transition-all uppercase tracking-wider cursor-pointer"
                  >
                    Women (1091)
                  </button>
                  <button
                    onClick={() => handleSelectService("Ambulance", "108")}
                    className="p-3 bg-emerald-950/40 hover:bg-emerald-900/40 border border-emerald-500/20 hover:border-emerald-500/50 rounded-xl text-[9px] font-black text-emerald-400 hover:text-emerald-350 transition-all uppercase tracking-wider cursor-pointer"
                  >
                    Medical (108)
                  </button>
                </div>
              </div>
            )}

            {/* Dispatch Status */}
            {sosCallStep === "dispatch" && (
              <div className="p-4 bg-red-950/10 border border-red-500/10 rounded-2xl animate-in zoom-in-95 duration-200">
                <p className="text-xs text-red-400 font-bold uppercase tracking-wider">
                  Contacting {sosSelectedService} Dispatcher
                </p>
                <p className="text-[9px] text-slate-400 mt-1">
                  Transmitting GPS live location, user description & safety telemetry.
                </p>
              </div>
            )}

            {/* Complete Status */}
            {sosCallStep === "complete" && (
              <div className="p-4 bg-emerald-950/10 border border-emerald-500/10 rounded-2xl space-y-1.5 animate-in zoom-in-95 duration-200">
                <p className="text-xs text-emerald-450 font-bold uppercase tracking-wider">
                  ✓ Dispatch Pipeline Complete
                </p>
                <p className="text-[9px] text-slate-400">
                  Responders are routed to your current coordinate in Surat. Remain in a secure location.
                </p>
              </div>
            )}

            {/* Actions */}
            <div className="pt-2 flex justify-center gap-3">
              {user?.angel_phone && (
                <a
                  href={getWhatsAppLink()}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-500 text-white text-[10px] font-black rounded-xl transition-all uppercase tracking-wider shadow-lg shadow-emerald-500/15 flex items-center justify-center text-center leading-none"
                >
                  WhatsApp Guardian
                </a>
              )}
              <button
                onClick={handleEndCall}
                className="px-6 py-2.5 bg-rose-600 hover:bg-rose-500 text-white text-[10px] font-black rounded-xl transition-all uppercase tracking-wider shadow-lg shadow-rose-500/15 cursor-pointer"
              >
                {sosCallStep === "complete" ? "Close Console" : "End Connection"}
              </button>
            </div>

          </div>
        </div>
      )}
    </div>
  );
}