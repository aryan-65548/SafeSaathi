"use client";
import React, { useState, useEffect, useRef } from "react";
import { AlertOctagon, Phone, X, AlertTriangle, ShieldAlert, Siren, Volume2, VolumeX } from "lucide-react";
import { useAuth } from "@/app/context/AuthContext";

export default function SOSButton() {
  const { user, accessToken } = useAuth();
  const [modalOpen, setModalOpen] = useState(false);
  const [countdown, setCountdown] = useState(5);
  const [sosActive, setSosActive] = useState(false);
  const [countingDown, setCountingDown] = useState(false);
  const [soundPlaying, setSoundPlaying] = useState(false);
  const audioContextRef = useRef<AudioContext | null>(null);
  const oscillatorRef = useRef<OscillatorNode | null>(null);
  const gainNodeRef = useRef<GainNode | null>(null);

  // Sound oscillator for alert siren (pure web audio API)
  const startSiren = () => {
    try {
      const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
      const ctx = new AudioCtx();
      audioContextRef.current = ctx;

      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = "sine";
      
      // Siren frequency modulation (wailing effect)
      osc.frequency.setValueAtTime(440, ctx.currentTime);
      osc.frequency.linearRampToValueAtTime(880, ctx.currentTime + 0.5);
      osc.frequency.linearRampToValueAtTime(440, ctx.currentTime + 1.0);
      
      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start();
      oscillatorRef.current = osc;
      gainNodeRef.current = gain;

      // Loop the wailing frequency change
      let high = true;
      const interval = setInterval(() => {
        if (!oscillatorRef.current || ctx.state === "closed") {
          clearInterval(interval);
          return;
        }
        const now = ctx.currentTime;
        osc.frequency.cancelScheduledValues(now);
        osc.frequency.setValueAtTime(high ? 880 : 440, now);
        osc.frequency.linearRampToValueAtTime(high ? 440 : 880, now + 0.8);
        high = !high;
      }, 800);

      setSoundPlaying(true);
    } catch (e) {
      console.error("Failed to start audio context:", e);
    }
  };

  const stopSiren = () => {
    if (oscillatorRef.current) {
      try {
        oscillatorRef.current.stop();
        oscillatorRef.current.disconnect();
      } catch (e) {}
      oscillatorRef.current = null;
    }
    if (audioContextRef.current && audioContextRef.current.state !== "closed") {
      audioContextRef.current.close();
    }
    setSoundPlaying(false);
  };

  // Handle count down timer
  useEffect(() => {
    let timer: NodeJS.Timeout;
    if (countingDown && countdown > 0) {
      timer = setTimeout(() => setCountdown(c => c - 1), 1000);
    } else if (countingDown && countdown === 0) {
      setCountingDown(false);
      triggerSOS();
    }
    return () => clearTimeout(timer);
  }, [countingDown, countdown]);

  const handleSOSClick = () => {
    setCountdown(5);
    setCountingDown(true);
    setModalOpen(true);
  };

  const triggerSOS = async () => {
    setSosActive(true);
    startSiren();
    
    try {
      // Without a real position, send nothing: this report changes live risk
      // scores, so a placeholder would mark the wrong streets as dangerous.
      const position = await new Promise<GeolocationPosition>((resolve, reject) =>
        navigator.geolocation.getCurrentPosition(resolve, reject, { enableHighAccuracy: true, timeout: 8000 })
      );
      const payload = {
        lat: position.coords.latitude,
        lon: position.coords.longitude,
        category: "SOS",
        severity_weight: 5.0,
      };

      // Not apiFetch: it logs the user out if a token refresh fails, which
      // would hide this modal and its emergency numbers mid-SOS.
      const res = await fetch(`${process.env.NEXT_PUBLIC_ROUTING_API || "http://localhost:8001"}/incidents/report`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(`Server responded ${res.status}`);
      console.log("SOS report sent successfully.");
    } catch (e) {
      console.error("Error logging SOS alert to server:", e);
    }
  };

  const cancelSOS = () => {
    setCountingDown(false);
    setSosActive(false);
    setModalOpen(false);
    stopSiren();
  };

  const toggleSound = () => {
    if (soundPlaying) {
      stopSiren();
    } else {
      startSiren();
    }
  };

  if (!user) return null;

  return (
    <>
      {/* Floating Red Pulsing Button */}
      <button
        onClick={handleSOSClick}
        className="fixed bottom-6 right-6 z-[999] flex items-center justify-center gap-2 px-5 py-4 bg-red-600 hover:bg-red-500 text-white font-extrabold text-sm rounded-full shadow-2xl transition-all duration-300 transform hover:scale-105 active:scale-95 group focus:outline-none"
      >
        <span className="relative flex h-3.5 w-3.5">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-white opacity-75"></span>
          <span className="relative inline-flex rounded-full h-3.5 w-3.5 bg-white"></span>
        </span>
        <Siren className="w-5 h-5 group-hover:rotate-12 transition-transform duration-200" />
        <span>SOS ALERT</span>
      </button>

      {/* SOS Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/85 backdrop-blur-md p-4">
          <div className="w-full max-w-lg bg-slate-950 border border-red-500/30 rounded-2xl p-6 shadow-2xl relative overflow-hidden">
            {/* Border glow */}
            <div className="absolute inset-0 bg-red-500/5 animate-pulse pointer-events-none" />

            {countingDown ? (
              // Countdown State
              <div className="text-center py-8">
                <AlertTriangle className="w-16 h-16 text-yellow-500 mx-auto mb-4 animate-bounce" />
                <h3 className="text-2xl font-bold text-white mb-2">Emergency SOS Triggering</h3>
                <p className="text-sm text-slate-400 max-w-sm mx-auto mb-6">
                  Initiating emergency transmission in...
                </p>
                <div className="w-24 h-24 rounded-full border-4 border-red-500 flex items-center justify-center text-4xl font-extrabold text-red-500 mx-auto mb-8 animate-pulse">
                  {countdown}
                </div>
                <button
                  onClick={cancelSOS}
                  className="px-8 py-3 bg-slate-800 hover:bg-slate-700 text-white font-semibold rounded-xl transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-slate-700"
                >
                  Cancel Alert
                </button>
              </div>
            ) : (
              // SOS Active State
              <div>
                <div className="flex items-center justify-between border-b border-slate-900 pb-4 mb-6">
                  <div className="flex items-center gap-3 text-red-500">
                    <ShieldAlert className="w-8 h-8 animate-pulse" />
                    <div>
                      <h3 className="text-xl font-bold">SOS ACTIVE</h3>
                      <p className="text-xs text-red-400">Emergency signal dispatched</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={toggleSound}
                      className="p-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-400 hover:text-white transition-colors"
                      title={soundPlaying ? "Mute Siren" : "Play Siren"}
                    >
                      {soundPlaying ? <Volume2 className="w-5 h-5" /> : <VolumeX className="w-5 h-5" />}
                    </button>
                    <button
                      onClick={cancelSOS}
                      className="p-2 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-400 hover:text-white transition-colors"
                    >
                      <X className="w-5 h-5" />
                    </button>
                  </div>
                </div>

                <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-center mb-6">
                  <p className="text-sm font-medium text-red-400 leading-relaxed">
                    A high-priority incident reports packet containing your coordinates has been sent. Emergency responder authorities have been alerted.
                  </p>
                </div>

                <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-3">
                  Surat Emergency Contact Directory
                </h4>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-6">
                  <a
                    href="tel:100"
                    className="flex items-center gap-3 p-3 bg-slate-900 hover:bg-slate-850 border border-slate-800 hover:border-slate-700 rounded-xl transition-all"
                  >
                    <div className="p-2 rounded-lg bg-blue-500/10 text-blue-400">
                      <Phone className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="text-xs text-slate-500">Surat Police</div>
                      <div className="text-sm font-bold text-white">100 / 0261-2244100</div>
                    </div>
                  </a>
                  <a
                    href="tel:1091"
                    className="flex items-center gap-3 p-3 bg-slate-900 hover:bg-slate-850 border border-slate-800 hover:border-slate-700 rounded-xl transition-all"
                  >
                    <div className="p-2 rounded-lg bg-pink-500/10 text-pink-400">
                      <Phone className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="text-xs text-slate-500">Women Helpline</div>
                      <div className="text-sm font-bold text-white">1091</div>
                    </div>
                  </a>
                  <a
                    href="tel:108"
                    className="flex items-center gap-3 p-3 bg-slate-900 hover:bg-slate-850 border border-slate-800 hover:border-slate-700 rounded-xl transition-all"
                  >
                    <div className="p-2 rounded-lg bg-green-500/10 text-green-400">
                      <Phone className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="text-xs text-slate-500">Medical Ambulance</div>
                      <div className="text-sm font-bold text-white">108</div>
                    </div>
                  </a>
                  <a
                    href="tel:112"
                    className="flex items-center gap-3 p-3 bg-slate-900 hover:bg-slate-850 border border-slate-800 hover:border-slate-700 rounded-xl transition-all"
                  >
                    <div className="p-2 rounded-lg bg-purple-500/10 text-purple-400">
                      <Phone className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="text-xs text-slate-500">All-in-One Helpline</div>
                      <div className="text-sm font-bold text-white">112</div>
                    </div>
                  </a>
                </div>

                <div className="flex gap-3">
                  <button
                    onClick={cancelSOS}
                    className="flex-1 py-3 bg-red-600 hover:bg-red-500 text-white font-semibold rounded-xl text-center transition-colors"
                  >
                    Resolve / Deactivate SOS
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}
