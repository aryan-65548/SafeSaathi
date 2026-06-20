"use client";
import { useEffect, useRef, useState } from "react";
import {
  MapContainer, TileLayer, GeoJSON, Polyline, Marker, useMap
} from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

const SURAT_CENTER: [number, number] = [21.1702, 72.8311];
const API = process.env.NEXT_PUBLIC_ROUTING_API;

const ROUTE_COLORS: Record<string, string> = {
  fastest: "#ef4444",
  balanced: "#f97316",
  safest: "#22c55e",
};

const ROUTE_LABELS: Record<string, string> = {
  fastest: "⚡ Fastest",
  balanced: "⚖️ Balanced",
  safest: "🛡️ Safest",
};

const BUCKET_LABELS: Record<string, string> = {
  day: "☀️ Day",
  evening: "🌆 Evening",
  night: "🌙 Night",
};

function riskColor(score: number) {
  if (score > 0.7) return "#dc2626";
  if (score > 0.4) return "#f97316";
  if (score > 0.15) return "#facc15";
  return "#86efac";
}

function FlyTo({ coords }: { coords: [number, number] | null }) {
  const map = useMap();
  useEffect(() => { if (coords) map.flyTo(coords, 14, { duration: 1.2 }); }, [coords]);
  return null;
}

function SearchBox({
  label, value, onChange, onSelect
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  onSelect: (r: any) => void;
}) {
  const [results, setResults] = useState<any[]>([]);
  const timer = useRef<any>(null);

  function handleChange(v: string) {
    onChange(v);
    clearTimeout(timer.current);
    if (v.length < 2) { setResults([]); return; }
    timer.current = setTimeout(async () => {
      const res = await fetch(`${API}/geocode?q=${encodeURIComponent(v)}`);
      setResults(await res.json());
    }, 400);
  }

  return (
    <div className="relative">
      <input
        className="w-full bg-gray-800 text-white text-sm rounded px-3 py-2 outline-none placeholder-gray-400"
        placeholder={label}
        value={value}
        onChange={e => handleChange(e.target.value)}
      />
      {results.length > 0 && (
        <div className="absolute z-50 top-full left-0 right-0 bg-gray-800 rounded shadow-lg mt-1">
          {results.map((r, i) => (
            <div
              key={i}
              className="px-3 py-2 text-sm text-white hover:bg-gray-700 cursor-pointer"
              onClick={() => { onSelect(r); onChange(r.name); setResults([]); }}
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
  const [heatmap, setHeatmap] = useState<any>(null);
  const [routes, setRoutes] = useState<any[]>([]);
  const [activeRoute, setActiveRoute] = useState<string>("safest");
  const [origin, setOrigin] = useState({ text: "", lat: 0, lon: 0 });
  const [dest, setDest] = useState({ text: "", lat: 0, lon: 0 });
  const [status, setStatus] = useState("");
  const [flyTo, setFlyTo] = useState<[number, number] | null>(null);
  const [showSteps, setShowSteps] = useState(false);
  const [liveUpdate, setLiveUpdate] = useState(false);
  const [timeBucket, setTimeBucket] = useState<string>("day");

  // Heatmap load — refetches whenever the selected time bucket changes
  useEffect(() => {
    fetch(`${API}/heatmap?min_lat=21.10&min_lon=72.75&max_lat=21.25&max_lon=72.90&resolution=8&time_bucket=${timeBucket}`)
      .then(r => r.json()).then(setHeatmap);
  }, [timeBucket]);

  // Live heatmap updates via WebSocket
  useEffect(() => {
    if (!API) return;
    const wsUrl = API.replace("http", "ws") + "/ws/heatmap";
    const ws = new WebSocket(wsUrl);

    ws.onmessage = (event) => {
      const update = JSON.parse(event.data);
      setHeatmap((prev: any) => {
        if (!prev) return prev;
        const features = prev.features.filter(
          (f: any) => f.properties.h3_index !== update.h3_index
        );
        features.push({
          type: "Feature",
          geometry: update.geometry,
          properties: { h3_index: update.h3_index, risk_score: update.risk_score },
        });
        return { type: "FeatureCollection", features };
      });
      setLiveUpdate(true);
      setTimeout(() => setLiveUpdate(false), 1500);
    };

    ws.onerror = (e) => console.error("Heatmap WebSocket error:", e);

    return () => ws.close();
  }, []);

  async function handleGo() {
    if (!origin.lat || !dest.lat) { setStatus("Please select both origin and destination"); return; }
    setStatus("Finding routes...");
    setRoutes([]);
    const res = await fetch(`${API}/route`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        origin_lat: origin.lat, origin_lon: origin.lon,
        dest_lat: dest.lat, dest_lon: dest.lon,
        time_bucket: timeBucket,
      }),
    });
    const data = await res.json();
    setRoutes(data.variants);
    setActiveRoute("safest");
    setStatus("");
    if (data.variants[0]?.path?.length) {
      const mid = data.variants[0].path[Math.floor(data.variants[0].path.length / 2)];
      setFlyTo([mid[0], mid[1]]);
    }
  }

  const active = routes.find(r => r.label === activeRoute);

  return (
    <div className="flex h-screen bg-gray-950 text-white">
      {/* Left panel */}
      <div className="w-80 flex flex-col gap-3 p-4 z-10 bg-gray-900 shadow-xl overflow-y-auto">
        <div className="flex items-center justify-between">
          <div className="text-xl font-bold text-white">🛡️ SafeSaathi</div>
          {liveUpdate && (
            <span className="text-xs text-green-400 animate-pulse">● live update</span>
          )}
        </div>
        <div className="text-xs text-gray-400">Risk-aware navigation for Surat</div>

        {/* Time bucket selector */}
        <div className="flex gap-1">
          {["day", "evening", "night"].map(b => (
            <button
              key={b}
              onClick={() => setTimeBucket(b)}
              className={`flex-1 text-xs rounded py-1.5 transition-colors ${
                timeBucket === b ? "bg-blue-600 text-white" : "bg-gray-800 text-gray-400 hover:bg-gray-700"
              }`}
            >
              {BUCKET_LABELS[b]}
            </button>
          ))}
        </div>

        <SearchBox
          label="From — e.g. Adajan"
          value={origin.text}
          onChange={t => setOrigin(o => ({ ...o, text: t }))}
          onSelect={r => { setOrigin({ text: r.name, lat: r.lat, lon: r.lon }); setFlyTo([r.lat, r.lon]); }}
        />
        <SearchBox
          label="To — e.g. Udhana"
          value={dest.text}
          onChange={t => setDest(o => ({ ...o, text: t }))}
          onSelect={r => { setDest({ text: r.name, lat: r.lat, lon: r.lon }); }}
        />

        <button
          onClick={handleGo}
          className="bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold rounded py-2"
        >
          Get Routes
        </button>

        {status && <div className="text-sm text-gray-400">{status}</div>}

        {/* Route cards */}
        {routes.map(r => (
          <div
            key={r.label}
            onClick={() => { setActiveRoute(r.label); setShowSteps(false); }}
            className={`rounded-lg p-3 cursor-pointer border-2 transition-all ${
              activeRoute === r.label ? "border-blue-500 bg-gray-800" : "border-gray-700 bg-gray-850 hover:bg-gray-800"
            }`}
          >
            <div className="flex justify-between items-center">
              <span className="font-semibold text-sm" style={{ color: ROUTE_COLORS[r.label] }}>
                {ROUTE_LABELS[r.label]}
              </span>
              {r.label === "safest" && (
                <span className="text-xs bg-green-800 text-green-300 px-2 py-0.5 rounded-full">Recommended</span>
              )}
            </div>
            <div className="flex gap-4 mt-1 text-sm text-gray-300">
              <span>🕐 {r.eta_minutes} min</span>
              <span>📍 {(r.distance_m / 1000).toFixed(1)} km</span>
            </div>
            <div className="mt-1 text-xs text-gray-400">
              Safety score: <span className={r.safety_pct > 60 ? "text-green-400" : r.safety_pct > 30 ? "text-yellow-400" : "text-red-400"}>
                {r.safety_pct}%
              </span>
            </div>
          </div>
        ))}

        {/* Steps */}
        {active && (
          <button
            onClick={() => setShowSteps(s => !s)}
            className="text-sm text-blue-400 hover:text-blue-300 text-left"
          >
            {showSteps ? "Hide" : "Show"} turn-by-turn directions
          </button>
        )}
        {showSteps && active?.steps.map((step: any, i: number) => (
          <div key={i} className="bg-gray-800 rounded p-2 text-xs">
            <div className="font-medium text-white">{step.street}</div>
            <div className="text-gray-400">{step.distance_m}m · {step.risk_label}</div>
          </div>
        ))}
      </div>

      {/* Map */}
      <div className="flex-1 relative">
        <MapContainer center={SURAT_CENTER} zoom={13} className="h-full w-full">
          <TileLayer
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution="© OpenStreetMap contributors"
          />
          <FlyTo coords={flyTo} />

          {heatmap && (
            <GeoJSON
              key={JSON.stringify(heatmap)}
              data={heatmap}
              style={f => ({
                fillColor: riskColor(f?.properties.risk_score ?? 0),
                fillOpacity: 0.35,
                color: "transparent",
                weight: 0,
              })}
            />
          )}

          {/* Draw all routes dimmed, active route on top */}
          {routes.filter(r => r.label !== activeRoute).map(r => (
            <Polyline
              key={r.label}
              positions={r.path}
              pathOptions={{ color: ROUTE_COLORS[r.label], weight: 2, opacity: 0.3 }}
            />
          ))}
          {active && (
            <Polyline
              positions={active.path}
              pathOptions={{ color: ROUTE_COLORS[activeRoute], weight: 6, opacity: 0.9 }}
            />
          )}

          {origin.lat !== 0 && (
            <Marker position={[origin.lat, origin.lon]}
              icon={L.divIcon({ className: "", html: `<div style="background:#3b82f6;width:14px;height:14px;border-radius:50%;border:2px solid white"></div>` })}
            />
          )}
          {dest.lat !== 0 && (
            <Marker position={[dest.lat, dest.lon]}
              icon={L.divIcon({ className: "", html: `<div style="background:#ef4444;width:14px;height:14px;border-radius:50%;border:2px solid white"></div>` })}
            />
          )}
        </MapContainer>
      </div>
    </div>
  );
}
