"use client";
import React, { useEffect, useRef, useState } from "react";
import { useAuth } from "@/app/context/AuthContext";
import { TripPanel, TurnCard } from "@/components/Navigation";
import PlaceSearch from "@/components/PlaceSearch";
import RiskKey from "@/components/RiskKey";
import RouteMap, { type Camera } from "@/components/RouteMap";
import RoutePreview, { type Preview } from "@/components/RoutePreview";
import RouteResults, { routeName } from "@/components/RouteResults";
import { refusalReason } from "@/lib/errors";
import { distance } from "@/lib/format";
import { locate, LOCATION_PROBLEMS } from "@/lib/location";
import { useNavigation, useScreenAwake } from "@/lib/navigation";
import { currentTimeOfDay, ROUTING_API, useRiskCells, type Place, type Route, type TimeOfDay } from "@/lib/routing";

const TIMES: { value: TimeOfDay; name: string; hours: string }[] = [
  { value: "day", name: "Day", hours: "6 am to 6 pm" },
  { value: "evening", name: "Evening", hours: "6 pm to 10 pm" },
  { value: "night", name: "Night", hours: "10 pm to 6 am" }
];

/** Where a route starts: the device's position, or a place found by searching. */
type Origin = "me" | "search";

const ORIGINS: { value: Origin; name: string }[] = [
  { value: "me", name: "My location" },
  { value: "search", name: "Search" }
];

const ROUGH_M = 150; // a position less accurate than this could be a few streets away

const BUSY = { location: "Finding your location…", routes: "Finding routes…" };

/** The place in a "see on the map" link from the reports page: /map?lat=..&lon=.. */
function placeFromLink(): [number, number] | null {
  const params = new URLSearchParams(window.location.search);
  const lat = parseFloat(params.get("lat") ?? "");
  const lon = parseFloat(params.get("lon") ?? "");
  return Number.isFinite(lat) && Number.isFinite(lon) ? [lat, lon] : null;
}

interface Props {
  /** Following a route, instead of choosing one. */
  navigating: boolean;
  onNavigate: (navigating: boolean) => void;
}

export default function SafeMap({ navigating, onNavigate }: Props) {
  const { apiFetch } = useAuth();
  const [linkedPlace] = useState(placeFromLink);
  const [view, setView] = useState<[number, number][]>(linkedPlace ? [linkedPlace] : []);
  const [time, setTime] = useState(currentTimeOfDay);
  const [origin, setOrigin] = useState<Origin>("me");
  const [start, setStart] = useState<Place | null>(null);
  const [end, setEnd] = useState<Place | null>(null);
  const [routes, setRoutes] = useState<Route[]>([]);
  const [selectedLabel, setSelectedLabel] = useState<Route["label"]>("safest");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState<keyof typeof BUSY | null>(null);
  const [movedMap, setMovedMap] = useState(false); // during a trip, so it stops following
  const latest = useRef(0); // ignores answers to earlier requests
  const mapArea = useRef<HTMLDivElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const { cells, failed } = useRiskCells(time);

  // The safest route when there is one, otherwise the only one
  const selected = routes.find((route) => route.label === selectedLabel) ?? routes[0];

  const live = useNavigation(navigating && selected ? selected : null);
  useScreenAwake(navigating);
  // The step on screen during a trip: one the person chose, or the next one
  const tripStep = preview?.index ?? live.progress?.step_index ?? 0;
  // Without a position the map shows that step, instead of following the person
  let step = preview ? selected?.steps[preview.index] : undefined;
  if (navigating && !live.fix) step = selected?.steps[tripStep];
  let camera: Camera = "overview";
  if (navigating) camera = movedMap ? "free" : "follow";

  // On phones the map and routes are below the form
  useEffect(() => {
    if (routes.length > 0) mapArea.current?.scrollIntoView({ block: "start" });
  }, [routes]);

  const selectRoute = (label: Route["label"]) => {
    setSelectedLabel(label);
    setPreview(null);
  };

  const showStep = (index: number) => {
    setPreview({ index, playing: false });
    mapArea.current?.scrollIntoView({ block: "nearest" }); // on phones the directions are below the map
  };

  const clearRoutes = () => {
    latest.current++;
    setRoutes([]);
    setPreview(null);
    setMessage("");
    setBusy(null);
  };

  const chooseOrigin = (next: Origin) => {
    clearRoutes();
    setOrigin(next);
    setStart(null);
  };

  const plan = async (when: TimeOfDay, startFrom: Origin) => {
    clearRoutes();
    const request = latest.current;
    let from = start;
    if (!end || (startFrom === "search" && !from)) {
      setMessage(`Choose ${end ? "where you start" : "where you're going"} from the search results.`);
      return;
    }

    let note = "";
    if (startFrom === "me") {
      setBusy("location");
      const fix = await locate();
      if (request !== latest.current) return;
      if (typeof fix === "string") {
        setBusy(null);
        chooseOrigin("search");
        setMessage(`${LOCATION_PROBLEMS[fix]} Search for where you start instead.`);
        return;
      }
      from = { name: "My location", lat: fix.lat, lon: fix.lon };
      setStart(from);
      if (fix.accuracy > ROUGH_M) {
        note = `Your location is only accurate to about ${distance(fix.accuracy)}. If the start looks wrong, search for it instead.`;
      }
    }

    setBusy("routes");
    let found: Route[] = [];
    let problem = "";
    try {
      const res = await apiFetch(`${ROUTING_API}/route`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          origin_lat: from!.lat,
          origin_lon: from!.lon,
          dest_lat: end.lat,
          dest_lon: end.lon,
          time_bucket: when
        })
      });
      if (res.ok) found = (await res.json()).variants;
      else if (res.status === 404) problem = "There's no road route between these places.";
      else if (res.status === 422) problem = await refusalReason(res, "We can't plan a route between these places.");
      else problem = "We couldn't work out a route. Please try again.";
    } catch {
      problem = "We couldn't reach the server. Check your connection and try again.";
    }
    if (request !== latest.current) return;
    setBusy(null);
    setMessage(problem || note);
    setRoutes(found);
    setSelectedLabel("safest");
    if (found.length > 0) setView(found.flatMap((route) => route.path));
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    plan(time, origin);
  };

  const handleTime = (next: TimeOfDay) => {
    setTime(next);
    // Risk changes with the time of day, so routes on screen would be out of date
    if (busy || routes.length > 0) plan(next, origin);
  };

  const handlePlace = (place: Place | null) => {
    clearRoutes();
    if (place) setView([[place.lat, place.lon]]);
  };

  const startTrip = () => {
    setPreview(null);
    setMovedMap(false);
    onNavigate(true);
  };

  // Also moves the focus, as the button that was pressed is gone
  const endTrip = (keepRoutes: boolean) => {
    onNavigate(false);
    if (keepRoutes) setPreview(null);
    else clearRoutes();
    requestAnimationFrame(() => {
      const target = keepRoutes ? mapArea.current : heading.current;
      target?.focus({ preventScroll: true });
      target?.scrollIntoView({ block: "start" });
    });
  };

  const replan = () => {
    endTrip(false);
    setOrigin("me");
    plan(time, "me");
  };

  return (
    // On phones: the form, the map, then the routes. On wide screens the map is beside both.
    // During a trip: only the map, with the trip below or beside it.
    <main id="main" className={`flex min-w-0 flex-col lg:min-h-0 lg:flex-1 lg:flex-row ${navigating ? "min-h-0 flex-1" : "max-md:pb-16"}`}>
      <div className={navigating ? "hidden" : "contents bg-white lg:block lg:w-96 lg:shrink-0 lg:overflow-y-auto lg:p-6"}>
        <div className="bg-white p-5 lg:p-0">
          <h1 ref={heading} tabIndex={-1} className="title outline-none sm:text-3xl">Plan a safer route</h1>
          <form onSubmit={handleSubmit} className="mt-5 space-y-5">
            <fieldset>
              <legend className="label">From</legend>
              <div className="choices">
                {ORIGINS.map(({ value, name }) => (
                  <label key={value}>
                    <input
                      type="radio"
                      name="origin"
                      value={value}
                      checked={origin === value}
                      onChange={() => chooseOrigin(value)}
                      className="sr-only"
                    />
                    {name}
                  </label>
                ))}
              </div>
              {origin === "me" ? (
                <p className="mt-2 text-sm text-muted">We only look up your location when you find routes or get started.</p>
              ) : (
                <div className="mt-3">
                  <PlaceSearch id="from" label="Starting place" onSelect={(place) => { setStart(place); handlePlace(place); }} />
                </div>
              )}
            </fieldset>
            <PlaceSearch id="to" label="To" onSelect={(place) => { setEnd(place); handlePlace(place); }} />
            <fieldset>
              <legend className="label">Time of travel</legend>
              <div className="choices flex-col">
                {TIMES.map(({ value, name, hours }) => (
                  <label key={value}>
                    <input
                      type="radio"
                      name="time"
                      value={value}
                      checked={time === value}
                      onChange={() => handleTime(value)}
                      className="sr-only"
                    />
                    <span className="mr-auto pl-2">{name}</span>
                    <span className="pr-2 font-normal">{hours}</span>
                  </label>
                ))}
              </div>
            </fieldset>
            <button type="submit" disabled={busy !== null} className="btn btn-primary w-full">
              {busy ? BUSY[busy] : "Find routes"}
            </button>
          </form>
          <p aria-live="polite" className={message ? "notice mt-4 border-ink" : ""}>{message}</p>
        </div>

        {selected && (
          <div className="order-last bg-white p-5 lg:p-0 lg:pb-6 lg:pt-6">
            <RouteResults
              routes={routes}
              selected={selected}
              step={preview?.index}
              onSelect={selectRoute}
              onSelectStep={showStep}
              onStart={startTrip}
            />
          </div>
        )}
      </div>

      <div
        ref={mapArea}
        tabIndex={-1}
        className={`relative isolate outline-none lg:h-auto lg:flex-1 ${navigating ? "min-h-0 flex-1" : "h-[55dvh] shrink-0"}`}
      >
        <RouteMap
          cells={cells}
          routes={routes}
          selected={selected}
          start={start}
          end={end}
          linkedPlace={linkedPlace}
          camera={camera}
          view={view}
          step={step}
          position={live.fix}
          bearing={live.progress?.bearing}
          onSelectRoute={selectRoute}
          onSelectStep={showStep}
          onTouch={() => {
            setPreview((shown) => (shown?.playing ? { ...shown, playing: false } : shown));
            setMovedMap(true);
          }}
        />
        {selected && !navigating && <RoutePreview steps={selected.steps} preview={preview} onChange={setPreview} />}
        {selected && navigating && (
          <TurnCard steps={selected.steps} index={tripStep} live={live} browsing={preview !== null} onReplan={replan} />
        )}
        {navigating && live.fix && (movedMap || preview) && (
          <button
            onClick={() => { setPreview(null); setMovedMap(false); }}
            className="btn btn-primary absolute bottom-16 left-3 shadow-float"
          >
            Back to my position
          </button>
        )}

        {!navigating && <RiskKey failed={failed} />}
      </div>

      {selected && end && navigating && (
        <TripPanel
          route={selected}
          name={`${routeName(selected, routes)}${routes.length > 1 ? " route" : ""}`}
          destination={end}
          steps={selected.steps}
          index={tripStep}
          live={live}
          browsing={preview !== null}
          onShowStep={showStep}
          onBackToRoutes={() => endTrip(true)}
          onEnd={() => endTrip(false)}
        />
      )}
    </main>
  );
}
