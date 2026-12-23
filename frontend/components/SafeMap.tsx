"use client";
import { useEffect, useRef, useState } from "react";
import {
  MapContainer, TileLayer, Marker, useMap, Polyline, Popup
} from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.heat"; // Load smooth heatmap plugin
import { useAuth } from "@/app/context/AuthContext";
import Link from "next/link";
import { 
  ArrowLeft, Shield, Sun, Sunset, Moon, MapPin, 
  Navigation, Clock, Ruler, ShieldCheck, ChevronDown, 
  ChevronUp, Radio, Compass, Layers, Map
} from "lucide-react";

const SURAT_CENTER: [number, number] = [21.1702, 72.8311];
const API = process.env.NEXT_PUBLIC_ROUTING_API || "http://localhost:8001";

const ROUTE_COLORS: Record<string, string> = {
  fastest: "#ef4444",
  balanced: "#f97316",
  safest: "#10b981",
};

const ROUTE_LABELS: Record<string, string> = {
  fastest: "Fastest Path",
  balanced: "Balanced Path",
  safest: "Safest Path",
};

const BUCKET_ICONS: Record<string, any> = {
  day: Sun,
  evening: Sunset,
  night: Moon,
};

const BUCKET_LABELS: Record<string, string> = {
  day: "Day",
  evening: "Evening",
  night: "Night",
};

// React component wrapper for smooth leaflet heatmap rendering
function SmoothHeatmap({ points }: { points: [number, number, number][] }) {
  const map = useMap();

  useEffect(() => {
    if (!map) return;
    
    // Clear old heat layers if any, or let the useEffect cleanup handle it
    const heatLayer = (L as any).heatLayer(points, {
      radius: 35,
      blur: 20,
      maxZoom: 16,
      max: 1.0,
      gradient: {
        0.1: "#3b82f6", // Blue (safe)
        0.3: "#06b6d4", // Cyan
        0.5: "#10b981", // Green
        0.7: "#f59e0b", // Yellow/Orange
        1.0: "#ef4444"  // Red (highest risk)
      }
    }).addTo(map);

    return () => {
      map.removeLayer(heatLayer);
    };
  }, [map, points]);

  return null;
}

function FlyTo({ coords }: { coords: [number, number] | null }) {
  const map = useMap();
  useEffect(() => { 
    if (coords) {
      map.flyTo(coords, 14, { duration: 1.5 }); 
    }
  }, [coords, map]);
  return null;
}

function SearchBox({
  label, value, onChange, onSelect, icon: Icon
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  onSelect: (r: any) => void;
  icon: any;
}) {
  const [results, setResults] = useState<any[]>([]);
  const [focused, setFocused] = useState(false);
  const timer = useRef<any>(null);

  function handleChange(v: string) {
    onChange(v);
    clearTimeout(timer.current);
    if (v.length < 2) { setResults([]); return; }
    timer.current = setTimeout(async () => {
      try {
        const res = await fetch(`${API}/geocode?q=${encodeURIComponent(v)}`);
        if (res.ok) {
          setResults(await res.json());
        }
      } catch (err) {
        console.error("Geocoding failed:", err);
      }
    }, 400);
  }

  return (
    <div className="relative">
      <div className={`relative flex items-center bg-slate-950 border rounded-xl transition-all duration-200 ${
        focused ? "border-blue-500 ring-2 ring-blue-500/10" : "border-slate-800 hover:border-slate-700"
      }`}>
        <Icon className="absolute left-3.5 w-4 h-4 text-slate-500" />
        <input
          className="w-full pl-10 pr-3 py-2.5 bg-transparent text-white text-xs outline-none placeholder-slate-500"
          placeholder={label}
          value={value}
          onFocus={() => setFocused(true)}
          onBlur={() => setTimeout(() => setFocused(false), 200)}
          onChange={e => handleChange(e.target.value)}
        />
      </div>
      {results.length > 0 && focused && (
        <div className="absolute z-50 top-full left-0 right-0 bg-slate-900 border border-slate-800 rounded-xl shadow-2xl mt-1 max-h-48 overflow-y-auto">
          {results.map((r, i) => (
            <div
              key={i}
              className="px-4 py-2.5 text-xs text-slate-300 hover:text-white hover:bg-slate-850 cursor-pointer transition-colors border-b border-slate-950 last:border-0"
              onMouseDown={() => { 
                onSelect(r); 
                onChange(r.name); 
                setResults([]); 
              }}
            >
              {r.name}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function SafeMap() {
  const { apiFetch } = useAuth();
  const [heatmap, setHeatmap] = useState<any>(null);
  const [heatmapPoints, setHeatmapPoints] = useState<[number, number, number][]>([]);
  const [routes, setRoutes] = useState<any[]>([]);
  const [activeRoute, setActiveRoute] = useState<string>("safest");
  const [origin, setOrigin] = useState({ text: "", lat: 0, lon: 0 });
  const [dest, setDest] = useState({ text: "", lat: 0, lon: 0 });
  const [status, setStatus] = useState("");
  const [flyTo, setFlyTo] = useState<[number, number] | null>(null);
  const [showSteps, setShowSteps] = useState(false);
  const [liveUpdate, setLiveUpdate] = useState(false);
  const [timeBucket, setTimeBucket] = useState<string>("day");
  
  // Spot focusing from URL query params
  const [focusedSpot, setFocusedSpot] = useState<{ lat: number; lon: number } | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const latStr = params.get("lat");
      const lonStr = params.get("lon");
      if (latStr && lonStr) {
        const lat = parseFloat(latStr);
        const lon = parseFloat(lonStr);
        if (!isNaN(lat) && !isNaN(lon)) {
          setFocusedSpot({ lat, lon });
          setFlyTo([lat, lon]);
        }
      }
    }
  }, []);
  
  // Map styles: standard streets, filtered dark, or hybrid satellite
  const [mapStyle, setMapStyle] = useState<"streets" | "dark" | "satellite">("streets");

  // Heatmap load — refetches whenever the selected time bucket changes
  useEffect(() => {
    apiFetch(`${API}/heatmap?min_lat=21.10&min_lon=72.75&max_lat=21.25&max_lon=72.90&resolution=8&time_bucket=${timeBucket}`)
      .then(r => r.json())
      .then(setHeatmap)
      .catch(err => console.error("Error loading heatmap:", err));
  }, [timeBucket, apiFetch]);

  // Convert H3 polygon geometries in heatmap FeatureCollection into centroids for leaflet.heat
  useEffect(() => {
    if (!heatmap || !heatmap.features) {
      setHeatmapPoints([]);
      return;
    }

    const points: [number, number, number][] = heatmap.features
      .map((f: any) => {
        if (!f.geometry || !f.geometry.coordinates || f.geometry.coordinates.length === 0) {
          return null;
        }
        const coords = f.geometry.coordinates[0];
        if (!coords || coords.length === 0) return null;

        // Calculate polygon centroid (average vertices)
        let latSum = 0;
        let lonSum = 0;
        coords.forEach((coord: [number, number]) => {
          lonSum += coord[0];
          latSum += coord[1];
        });

        const centerLat = latSum / coords.length;
        const centerLon = lonSum / coords.length;
        const score = f.properties?.risk_score ?? 0;

        return [centerLat, centerLon, score] as [number, number, number];
      })
      .filter((p: any): p is [number, number, number] => p !== null);

    setHeatmapPoints(points);
  }, [heatmap]);

  // Live heatmap updates via WebSocket
  useEffect(() => {
    if (!API) return;
    const wsUrl = API.replace("http", "ws") + "/ws/heatmap";
    const ws = new WebSocket(wsUrl);

    ws.onmessage = (event) => {
      const update = JSON.parse(event.data);
      setHeatmap((prev: any) => {
        if (!prev?.features) return prev;
        // Only apply scores for the time of day currently on screen
        const changed = update.cells.filter((c: any) => c.scores[prev.time_bucket]);
        const changedIds = new Set(changed.map((c: any) => c.h3_index));
        return {
          ...prev,
          features: [
            ...prev.features.filter((f: any) => !changedIds.has(f.properties.h3_index)),
            ...changed.map((c: any) => ({
              type: "Feature",
              geometry: c.geometry,
              properties: { h3_index: c.h3_index, risk_score: c.scores[prev.time_bucket].heatmap_score },
            })),
          ],
        };
      });
      setLiveUpdate(true);
      setTimeout(() => setLiveUpdate(false), 2000);
    };

    ws.onerror = (e) => console.error("Heatmap WebSocket error:", e);

    return () => ws.close();
  }, []);

  async function handleGo() {
    if (!origin.lat || !dest.lat) { 
      setStatus("Please select both origin and destination"); 
      return; 
    }
    setStatus("Finding safest paths...");
    setRoutes([]);
    try {
      const res = await apiFetch(`${API}/route`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          origin_lat: origin.lat,
          origin_lon: origin.lon,
          dest_lat: dest.lat,
          dest_lon: dest.lon,
          time_bucket: timeBucket,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setRoutes(data.variants);
        // The API leaves out "safest" when no route is meaningfully safer
        const hasSafest = data.variants.some((v: { label: string }) => v.label === "safest");
        setActiveRoute(hasSafest ? "safest" : "fastest");
        setShowSteps(false);
        setStatus("");
        if (data.variants[0]?.path?.length) {
          const mid = data.variants[0].path[Math.floor(data.variants[0].path.length / 2)];
          setFlyTo([mid[0], mid[1]]);
        }
      } else {
        setStatus("No safe routes found between these locations.");
      }
    } catch (err) {
      console.error(err);
      setStatus("An error occurred during path calculation.");
    }
  }

  const active = routes.find(r => r.label === activeRoute);
  const recommended = routes.some(r => r.label === "safest") ? "safest" : "fastest";
  // Red would look like a warning on the only route there is
  const routeColor = (label: string) => label === recommended ? ROUTE_COLORS.safest : ROUTE_COLORS[label];

  return (
    <div className="flex h-screen bg-[#070a13] text-white overflow-hidden font-sans">
      {/* Left sidebar */}
      <div className="w-80 flex flex-col gap-4 p-4 z-10 bg-slate-900/90 backdrop-blur-md border-r border-slate-800 shadow-2xl overflow-y-auto">
        
        {/* Header with back navigation */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <Link 
            href="/"
            className="flex items-center gap-2 text-slate-400 hover:text-white text-xs font-semibold transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Dashboard</span>
          </Link>
          {liveUpdate && (
            <span className="flex items-center gap-1 text-[9px] font-bold text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded-full animate-pulse">
              <Radio className="w-2.5 h-2.5 animate-spin" />
              <span>LIVE</span>
            </span>
          )}
        </div>

        {/* Title */}
        <div>
          <h2 className="text-lg font-black tracking-tight text-white flex items-center gap-1.5">
            <Shield className="w-5 h-5 text-blue-400 shrink-0" />
            <span>Safe Routes</span>
          </h2>
          <p className="text-[10px] text-slate-500 mt-0.5">
            Compare paths by safety rating and travel duration
          </p>
        </div>

        {/* Map style selector */}
        <div className="space-y-1.5">
          <label className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
            Map Style
          </label>
          <div className="flex gap-1.5 bg-slate-950 p-1 rounded-xl border border-slate-800/80">
            {[
              { id: "streets", label: "Streets", icon: Map },
              { id: "dark", label: "Dark Mode", icon: Moon },
              { id: "satellite", label: "Satellite", icon: Layers }
            ].map(style => {
              const Icon = style.icon;
              const isSelected = mapStyle === style.id;
              return (
                <button
                  key={style.id}
                  onClick={() => setMapStyle(style.id as any)}
                  className={`flex-1 flex items-center justify-center gap-1.5 text-[9px] font-bold rounded-lg py-1.5 transition-all duration-200 ${
                    isSelected 
                      ? "bg-blue-600 text-white shadow-md shadow-blue-500/10" 
                      : "text-slate-400 hover:text-white hover:bg-slate-900"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{style.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Time bucket selector */}
        <div className="space-y-1.5">
          <label className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
            Time Bucket
          </label>
          <div className="flex gap-1.5 bg-slate-950 p-1 rounded-xl border border-slate-800/80">
            {["day", "evening", "night"].map(b => {
              const Icon = BUCKET_ICONS[b];
              const isSelected = timeBucket === b;
              return (
                <button
                  key={b}
                  onClick={() => setTimeBucket(b)}
                  className={`flex-1 flex items-center justify-center gap-1 text-[10px] font-bold rounded-lg py-1.5 transition-all duration-200 ${
                    isSelected 
                      ? "bg-blue-600 text-white shadow-md shadow-blue-500/10" 
                      : "text-slate-400 hover:text-white hover:bg-slate-900"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{BUCKET_LABELS[b]}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Search selectors */}
        <div className="space-y-2">
          <SearchBox
            label="Origin (e.g. Adajan)"
            value={origin.text}
            icon={MapPin}
            onChange={t => setOrigin(o => ({ ...o, text: t }))}
            onSelect={r => { 
              setOrigin({ text: r.name, lat: r.lat, lon: r.lon }); 
              setFlyTo([r.lat, r.lon]); 
            }}
          />
          <SearchBox
            label="Destination (e.g. Udhana)"
            value={dest.text}
            icon={Compass}
            onChange={t => setDest(o => ({ ...o, text: t }))}
            onSelect={r => { 
              setDest({ text: r.name, lat: r.lat, lon: r.lon }); 
            }}
          />
        </div>

        <button
          onClick={handleGo}
          className="w-full flex items-center justify-center gap-2 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white text-xs font-bold py-3 px-4 rounded-xl transition-all duration-200 transform hover:scale-[1.01] active:scale-[0.99] shadow-lg shadow-blue-500/10"
        >
          <Navigation className="w-4 h-4" />
          <span>Find Safe Routes</span>
        </button>

        {status && (
          <div className="p-3 bg-slate-950/60 border border-slate-800 text-slate-400 text-xs rounded-xl">
            {status}
          </div>
        )}

        {/* Route variants selection */}
        {routes.length > 0 && (
          <div className="space-y-2.5">
            <h3 className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
              Available Routes
            </h3>
            {routes.map(r => {
              const isSelected = activeRoute === r.label;
              return (
                <div
                  key={r.label}
                  onClick={() => { 
                    setActiveRoute(r.label); 
                    setShowSteps(false); 
                  }}
                  className={`relative p-3.5 rounded-xl cursor-pointer border transition-all duration-200 flex flex-col justify-between ${
                    isSelected 
                      ? "bg-slate-800/80 border-blue-500 ring-1 ring-blue-500/20" 
                      : "bg-slate-950/40 border-slate-800 hover:border-slate-700 hover:bg-slate-950/80"
                  }`}
                >
                  <div className="flex justify-between items-center mb-2">
                    <span 
                      className="font-bold text-xs" 
                      style={{ color: routeColor(r.label) }}
                    >
                      {ROUTE_LABELS[r.label]}
                    </span>
                    {r.label === recommended && (
                      <span className="text-[9px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2 py-0.5 rounded-full">
                        Recommended
                      </span>
                    )}
                  </div>

                  <div className="grid grid-cols-3 gap-2 border-t border-slate-800/40 pt-2 text-[10px] text-slate-400 font-semibold">
                    <div className="flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-slate-500" />
                      <span>{r.eta_minutes}m</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <Ruler className="w-3.5 h-3.5 text-slate-500" />
                      <span>{(r.distance_m / 1000).toFixed(1)}km</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <ShieldCheck className="w-3.5 h-3.5 text-slate-500" />
                      <span className={r.safety_pct > 60 ? "text-emerald-400" : r.safety_pct > 30 ? "text-yellow-400" : "text-red-400"}>
                        {r.safety_pct}%
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
            {recommended === "fastest" && (
              <p className="text-[11px] text-slate-400 leading-relaxed">
                No meaningfully safer route was found. Safety ratings are based on reported incidents and are not a guarantee.
              </p>
            )}
          </div>
        )}

        {/* Steps List toggle */}
        {active && (
          <div className="mt-2 border-t border-slate-800/80 pt-3">
            <button
              onClick={() => setShowSteps(s => !s)}
              className="flex items-center justify-between w-full text-xs font-bold text-blue-400 hover:text-blue-300 transition-colors"
            >
              <span>Turn-by-turn directions</span>
              {showSteps ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>
            
            {showSteps && (
              <div className="mt-3 space-y-2 max-h-48 overflow-y-auto pr-1">
                {active.steps.map((step: any, i: number) => (
                  <div key={i} className="bg-slate-950/80 border border-slate-850 rounded-xl p-3 text-[11px] leading-relaxed">
                    <div className="font-bold text-slate-200">{step.street || "Unnamed Road"}</div>
                    <div className="flex items-center justify-between text-slate-500 text-[10px] mt-1 font-semibold">
                      <span>{step.distance_m} meters</span>
                      <span className={
                        step.risk > 0.7
                          ? "text-red-400"
                          : step.risk > 0.4
                          ? "text-yellow-400"
                          : "text-emerald-400"
                      }>
                        {step.risk_label}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Map window */}
      <div className="flex-1 relative h-full w-full bg-slate-950">
        <MapContainer center={SURAT_CENTER} zoom={13} className="h-full w-full" zoomControl={false}>
          {mapStyle === "satellite" ? (
            <TileLayer
              key="satellite"
              url="https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}"
              attribution='&copy; Google Maps'
            />
          ) : (
            <TileLayer
              key="streets"
              className={mapStyle === "dark" ? "google-dark-tiles" : ""}
              url="https://mt1.google.com/vt/lyrs=m&x={x}&y={y}&z={z}"
              attribution='&copy; Google Maps'
            />
          )}

          <FlyTo coords={flyTo} />

          {/* Smooth Gaussian Heatmap Layer */}
          {heatmapPoints.length > 0 && (
            <SmoothHeatmap points={heatmapPoints} />
          )}

          {/* Faded routes */}
          {routes.filter(r => r.label !== activeRoute).map(r => (
            <Polyline
              key={r.label}
              positions={r.path}
              pathOptions={{ color: routeColor(r.label), weight: 3, opacity: 0.35 }}
            />
          ))}
          
          {/* Main route */}
          {active && (
            <Polyline
              positions={active.path}
              pathOptions={{ color: routeColor(active.label), weight: 6, opacity: 0.9, lineCap: "round", lineJoin: "round" }}
            />
          )}

          {origin.lat !== 0 && (
            <Marker position={[origin.lat, origin.lon]}
              icon={L.divIcon({ className: "", html: `<div style="background:#2563eb;width:14px;height:14px;border-radius:50%;border:2px solid white;box-shadow:0 0 10px rgba(37,99,235,0.5)"></div>` })}
            />
          )}
          {dest.lat !== 0 && (
            <Marker position={[dest.lat, dest.lon]}
              icon={L.divIcon({ className: "", html: `<div style="background:#dc2626;width:14px;height:14px;border-radius:50%;border:2px solid white;box-shadow:0 0 10px rgba(220,38,38,0.5)"></div>` })}
            />
          )}

          {focusedSpot && (
            <Marker position={[focusedSpot.lat, focusedSpot.lon]}
              icon={L.divIcon({
                className: "",
                html: `
                  <div class="relative flex items-center justify-center">
                    <div class="animate-ping absolute inline-flex h-8 w-8 rounded-full bg-red-500 opacity-75"></div>
                    <div class="relative rounded-full h-4.5 w-4.5 bg-red-600 border-2 border-white shadow-lg"></div>
                  </div>
                `
              })}
            >
              <Popup>
                <div className="text-slate-900 font-sans text-xs p-1">
                  <div className="font-bold border-b border-slate-200 pb-1 mb-1">Safety Alert Spot</div>
                  <div className="text-[10px]">Reported incident coordinate location.</div>
                </div>
              </Popup>
            </Marker>
          )}
        </MapContainer>
      </div>
    </div>
  );
}
