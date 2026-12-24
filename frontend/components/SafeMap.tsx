"use client";
import React, { useEffect, useRef, useState } from "react";
import { MapContainer, Marker, Pane, Polygon, Polyline, Popup, TileLayer, useMap, ZoomControl } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { useAuth } from "@/app/context/AuthContext";
import PlaceSearch from "@/components/PlaceSearch";
import RouteResults from "@/components/RouteResults";
import { END_ICON, PLACE_ICON, START_ICON, SURAT_CENTER, TILES } from "@/lib/map";
import { currentTimeOfDay, ROUTING_API, useRiskCells, type Place, type Route, type TimeOfDay } from "@/lib/routing";

const TIMES: { value: TimeOfDay; name: string; hours: string }[] = [
  { value: "day", name: "Day", hours: "6 am to 6 pm" },
  { value: "evening", name: "Evening", hours: "6 pm to 10 pm" },
  { value: "night", name: "Night", hours: "10 pm to 6 am" }
];

// Highest first. The limits match the risk labels in the routing engine.
const RISK_LEVELS = [
  { above: 0.7, name: "High", color: "#8f3d00" },
  { above: 0.4, name: "Medium", color: "#f08c00" },
  { above: 0.15, name: "Low", color: "#ffd75e" }
];

/** Moves the map to fit these points whenever they change. */
function ShowOnMap({ points }: { points: [number, number][] }) {
  const map = useMap();
  useEffect(() => {
    if (points.length === 0) return;
    const animate = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    map.fitBounds(points, { padding: [50, 50], maxZoom: 15, animate });
  }, [map, points]);
  return null;
}

/** The place in a "see on the map" link from the reports page: /map?lat=..&lon=.. */
function placeFromLink(): [number, number] | null {
  const params = new URLSearchParams(window.location.search);
  const lat = parseFloat(params.get("lat") ?? "");
  const lon = parseFloat(params.get("lon") ?? "");
  return Number.isFinite(lat) && Number.isFinite(lon) ? [lat, lon] : null;
}

export default function SafeMap() {
  const { apiFetch } = useAuth();
  const [linkedPlace] = useState(placeFromLink);
  const [view, setView] = useState<[number, number][]>(linkedPlace ? [linkedPlace] : []);
  const [time, setTime] = useState(currentTimeOfDay);
  const [start, setStart] = useState<Place | null>(null);
  const [end, setEnd] = useState<Place | null>(null);
  const [routes, setRoutes] = useState<Route[]>([]);
  const [selectedLabel, setSelectedLabel] = useState<Route["label"]>("safest");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const latest = useRef(0); // ignores answers to earlier requests
  const mapArea = useRef<HTMLDivElement>(null);
  const { cells, failed } = useRiskCells(time);

  // The safest route when there is one, otherwise the only one
  const selected = routes.find((route) => route.label === selectedLabel) ?? routes[0];

  // On phones the map and routes are below the form
  useEffect(() => {
    if (routes.length > 0) mapArea.current?.scrollIntoView({ block: "start" });
  }, [routes]);

  const clearRoutes = () => {
    latest.current++;
    setRoutes([]);
    setMessage("");
    setBusy(false);
  };

  const findRoutes = async (from: Place, to: Place, when: TimeOfDay) => {
    clearRoutes();
    const request = latest.current;
    setBusy(true);
    let found: Route[] = [];
    let problem = "";
    try {
      const res = await apiFetch(`${ROUTING_API}/route`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          origin_lat: from.lat,
          origin_lon: from.lon,
          dest_lat: to.lat,
          dest_lon: to.lon,
          time_bucket: when
        })
      });
      if (res.ok) found = (await res.json()).variants;
      else if (res.status === 404) problem = "There's no road route between these places.";
      else problem = "We couldn't work out a route. Please try again.";
    } catch {
      problem = "We couldn't reach the server. Check your connection and try again.";
    }
    if (request !== latest.current) return;
    setBusy(false);
    setMessage(problem);
    setRoutes(found);
    setSelectedLabel("safest");
    if (found.length > 0) setView(found.flatMap((route) => route.path));
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (start && end) findRoutes(start, end, time);
    else setMessage(`Choose ${start ? "where you're going" : "where you start"} from the search results.`);
  };

  const handleTime = (next: TimeOfDay) => {
    setTime(next);
    // Risk changes with the time of day, so routes on screen would be out of date
    if (start && end && (busy || routes.length > 0)) findRoutes(start, end, next);
  };

  const handlePlace = (place: Place | null) => {
    clearRoutes();
    if (place) setView([[place.lat, place.lon]]);
  };

  return (
    // On phones: the form, the map, then the routes. On wide screens the map is beside both.
    <main className="flex flex-col lg:min-h-0 lg:flex-1 lg:flex-row">
      <div className="contents lg:block lg:w-96 lg:shrink-0 lg:overflow-y-auto lg:border-r lg:border-line lg:p-6">
        <div className="p-5 lg:p-0">
          <h1 className="text-3xl font-bold leading-tight">Plan a safer route</h1>
          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <PlaceSearch id="from" label="From" onSelect={(place) => { setStart(place); handlePlace(place); }} />
            <PlaceSearch id="to" label="To" onSelect={(place) => { setEnd(place); handlePlace(place); }} />
            <fieldset>
              <legend className="label">Time of travel</legend>
              <div className="flex overflow-hidden rounded-md border border-field">
                {TIMES.map(({ value, name }) => (
                  <label
                    key={value}
                    className="flex min-h-11 flex-1 cursor-pointer items-center justify-center border-r border-field font-medium last:border-r-0 has-checked:bg-marigold has-checked:font-semibold has-focus-visible:outline-3 has-focus-visible:-outline-offset-3 has-focus-visible:outline-ink"
                  >
                    <input
                      type="radio"
                      name="time"
                      value={value}
                      checked={time === value}
                      onChange={() => handleTime(value)}
                      className="sr-only"
                    />
                    {name}
                  </label>
                ))}
              </div>
              <p className="mt-1.5 text-muted">{TIMES.find(({ value }) => value === time)?.hours}</p>
            </fieldset>
            <button type="submit" disabled={busy} className="btn btn-primary w-full">
              {busy ? "Finding routes…" : "Find routes"}
            </button>
          </form>
          <p aria-live="polite" className={message ? "notice mt-4 border-ink" : ""}>{message}</p>
        </div>

        {selected && (
          <div className="order-last p-5 pb-28 lg:p-0 lg:pb-6 lg:pt-6">
            <RouteResults routes={routes} selected={selected} onSelect={setSelectedLabel} />
          </div>
        )}
      </div>

      <div ref={mapArea} className="relative isolate h-[55dvh] shrink-0 lg:h-auto lg:flex-1">
        <MapContainer center={SURAT_CENTER} zoom={13} className="h-full w-full" zoomControl={false}>
          <TileLayer {...TILES} />
          <ZoomControl position="topright" />
          <ShowOnMap points={view} />

          {cells.map((cell) => {
            const level = RISK_LEVELS.find(({ above }) => cell.risk > above);
            return level && (
              <Polygon
                key={cell.id}
                positions={cell.outline}
                interactive={false}
                pathOptions={{ stroke: false, fillColor: level.color, fillOpacity: 0.5 }}
              />
            );
          })}

          <Pane name="routes" style={{ zIndex: 450 }}>
            {routes.filter((route) => route !== selected).map((route) => (
              <Polyline
                key={route.label}
                positions={route.path}
                pathOptions={{ color: "#5f5c54", weight: 5, dashArray: "2 9" }}
                eventHandlers={{ click: () => setSelectedLabel(route.label) }}
              />
            ))}
          </Pane>
          {selected && (
            <Pane name="selected-route" style={{ zIndex: 460 }}>
              <Polyline key={`${selected.label}-edge`} positions={selected.path} interactive={false} pathOptions={{ color: "#fff", weight: 11 }} />
              <Polyline key={selected.label} positions={selected.path} interactive={false} pathOptions={{ color: "#1d1b16", weight: 6 }} />
            </Pane>
          )}

          {start && <Marker position={[start.lat, start.lon]} icon={START_ICON} title={start.name} />}
          {end && <Marker position={[end.lat, end.lon]} icon={END_ICON} title={end.name} />}
          {linkedPlace && (
            <Marker position={linkedPlace} icon={PLACE_ICON} title="Reported incident">
              <Popup>An incident was reported around here. The exact place is hidden.</Popup>
            </Marker>
          )}
        </MapContainer>

        <div className="absolute left-3 top-3 z-[1000] rounded-md border border-line bg-white px-3 py-2">
          {failed ? (
            <p>Risk areas can&apos;t be loaded right now.</p>
          ) : (
            <>
              <p className="font-semibold">Reported risk</p>
              <ul className="flex gap-4">
                {[...RISK_LEVELS].reverse().map(({ name, color }) => (
                  <li key={name} className="flex items-center gap-1.5">
                    <span className="size-3.5" style={{ background: color }} />
                    {name}
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      </div>
    </main>
  );
}
