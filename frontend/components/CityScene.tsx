"use client";
import { useEffect, useRef, useState } from "react";
import { Map, Marker, type LayerSpecification, type StyleSpecification } from "maplibre-gl";
import { RINGS } from "@/components/Logo";
import { CITY_TRIP } from "@/lib/cityTrip";
import "@/lib/map"; // sets up MapLibre's worker and CSS

const SPEED = 32; // metres a second
const OPENING = 4; // seconds the camera takes to come down
const HIGH = 15; // buildings are flat at this zoom and at full height one level closer
const LOW = 16.2;

function roads(id: string, classes: string[], width: number, color: string): LayerSpecification {
  return {
    id,
    type: "line",
    source: "city",
    "source-layer": "transportation",
    filter: ["in", ["get", "class"], ["literal", classes]],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": color, "line-width": ["interpolate", ["exponential", 2], ["zoom"], 14, width / 4, 18, width * 4] },
  };
}

const STYLE: StyleSpecification = {
  version: 8,
  light: { anchor: "map", position: [1.4, 235, 40], color: "#d6fff0", intensity: 0.32 },
  sources: {
    city: { type: "vector", url: "https://tiles.openfreemap.org/planet" },
    trip: {
      type: "geojson",
      lineMetrics: true,
      data: { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: CITY_TRIP } },
    },
  },
  layers: [
    { id: "land", type: "background", paint: { "background-color": "#a4ebcd" } },
    { id: "green", type: "fill", source: "city", "source-layer": "landcover", paint: { "fill-color": "#89dfb9" } },
    { id: "water", type: "fill", source: "city", "source-layer": "water", paint: { "fill-color": "#45b8a8" } },
    roads("streets", ["minor", "service"], 3, "#c6f5e0"),
    roads("roads", ["secondary", "tertiary"], 7, "#defaed"),
    roads("main-roads", ["motorway", "trunk", "primary"], 10, "#f4fffa"),
    { id: "trip", type: "line", source: "trip", layout: { "line-cap": "round", "line-join": "round" }, paint: { "line-width": 9 } },
    {
      id: "buildings",
      type: "fill-extrusion",
      source: "city",
      "source-layer": "building",
      minzoom: 14,
      paint: {
        "fill-extrusion-color": [
          "interpolate", ["linear"], ["coalesce", ["get", "render_height"], 5], 4, "#b9f5dc", 20, "#d8fcec", 60, "#f4fffa",
        ],
        "fill-extrusion-height": [
          "interpolate", ["linear"], ["zoom"], HIGH, 0, HIGH + 1, ["*", 1.25, ["coalesce", ["get", "render_height"], 5]],
        ],
        "fill-extrusion-opacity": 0.97,
      },
    },
  ],
};

const EAST = 111_320 * Math.cos((21.19 * Math.PI) / 180); // metres in a degree of longitude in Surat
const NORTH = 111_320;

/** Metres travelled at each point of the trip. */
const TRAVELLED = CITY_TRIP.reduce<number[]>((sum, [lon, lat], i) => {
  const [lon0, lat0] = CITY_TRIP[Math.max(0, i - 1)];
  return [...sum, (sum[i - 1] ?? 0) + Math.hypot((lon - lon0) * EAST, (lat - lat0) * NORTH)];
}, []);
const LENGTH = TRAVELLED[TRAVELLED.length - 1];

function pointAt(metres: number): [number, number] {
  const m = Math.min(LENGTH, Math.max(0, metres));
  const i = Math.max(1, TRAVELLED.findIndex((t) => t >= m));
  const part = (m - TRAVELLED[i - 1]) / (TRAVELLED[i] - TRAVELLED[i - 1]);
  const [a, b] = [CITY_TRIP[i - 1], CITY_TRIP[i]];
  return [a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part];
}

/** Which way the trip goes around here, in degrees. Looks far both ways, so the camera swings gently through turns. */
function bearingAt(metres: number) {
  const [a, b] = [pointAt(metres - 150), pointAt(metres + 250)];
  return (Math.atan2((b[0] - a[0]) * EAST, (b[1] - a[1]) * NORTH) * 180) / Math.PI;
}

/** Decoration: the logo's dot travels through a 3D Surat. Fills its parent, and becomes a drawing of the roads if the map can't load. */
export default function CityScene({ centered = false }: { centered?: boolean }) {
  const container = useRef<HTMLDivElement>(null);
  const pausedNow = useRef(false); // for the drawing loop, which outlives renders
  const [paused, setPaused] = useState<boolean | null>(null); // null until something moves
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const box = container.current!;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let map: Map;
    try {
      map = new Map({
        container: box,
        style: STYLE,
        pitch: 62,
        zoomLevelsToOverscale: undefined, // the default asks for the same tile up to four times
        interactive: false,
        attributionControl: false, // the credit is at the bottom of the page
        fadeDuration: 0,
        pixelRatio: Math.min(devicePixelRatio, 1.5),
        canvasContextAttributes: { antialias: true },
      });
    } catch {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- only known by trying: the browser has no WebGL
      setFailed(true);
      return;
    }

    const element = document.createElement("div");
    element.className = "city-dot";
    element.innerHTML = `<svg viewBox="0 0 64 64"><circle class="city-pulse" cx="32" cy="32" r="30"/><path d="${RINGS}"/><circle cx="32" cy="32" r="8.5"/></svg>`;
    const dot = new Marker({ element, pitchAlignment: "map", rotationAlignment: "map", subpixelPositioning: true })
      .setLngLat(CITY_TRIP[0])
      .addTo(map);

    let metres = still ? 5200 : 0; // the still picture is of Nanpura, just over the bridge
    let seconds = still ? OPENING : 0;
    let bearing = bearingAt(metres);
    let lean = 0;
    let cursor = 0; // -1 at the left edge of the window, 1 at the right
    let last = 0;
    let frame = 0;

    const aim = () => {
      const down = 1 - (1 - Math.min(1, seconds / OPENING)) ** 3;
      const wide = box.clientWidth >= 640;
      dot.setLngLat(pointAt(metres));
      map.jumpTo({
        center: pointAt(metres),
        zoom: HIGH + (LOW - HIGH) * down,
        bearing: bearing - 28 + lean,
        // Beside the words, or under them on phones
        padding: centered ? { left: 0, right: 0, top: box.clientHeight * 0.2, bottom: 0 } : { left: wide ? box.clientWidth * 0.44 : 0, right: 0, top: box.clientHeight * (wide ? 0.2 : 0.6), bottom: 0 },
      });
    };
    aim(); // before anything loads, so only the tiles in this view are fetched

    const draw = () => {
      aim();
      map.setPaintProperty("trip", "line-gradient", [
        "step", ["line-progress"], "#ff8a5c", Math.max(0.0001, metres / LENGTH), "#14211d",
      ]);
      box.style.opacity = metres > LENGTH - 50 ? "0" : "1";
    };

    const tick = (now: number) => {
      const passed = last && !pausedNow.current ? Math.min(0.1, (now - last) / 1000) : 0;
      last = now;
      seconds += passed;
      metres += passed * SPEED;
      if (metres >= LENGTH) {
        metres = seconds = 0;
        bearing = bearingAt(0);
      }
      const turn = ((bearingAt(metres) - bearing + 540) % 360) - 180; // the short way round
      bearing += turn * Math.min(1, passed * 0.9);
      lean += (cursor * 14 - lean) * Math.min(1, passed * 2.5);
      draw();
      frame = requestAnimationFrame(tick);
    };

    const onMove = (e: PointerEvent) => { cursor = (e.clientX / innerWidth) * 2 - 1; };
    // Rests while it's scrolled out of view
    const watcher = new IntersectionObserver(([entry]) => {
      cancelAnimationFrame(frame);
      last = 0;
      if (entry.isIntersecting) frame = requestAnimationFrame(tick);
    });

    let broken = false;
    map.on("error", () => { broken = true; });
    map.once("load", () => {
      if (broken) {
        setFailed(true); // a route through an empty city would look odd
        return;
      }
      draw();
      if (still) {
        map.on("resize", draw);
        return;
      }
      window.addEventListener("pointermove", onMove);
      watcher.observe(box);
      setPaused(false);
    });
    return () => {
      cancelAnimationFrame(frame);
      watcher.disconnect();
      window.removeEventListener("pointermove", onMove);
      map.remove();
    };
  }, [centered]);

  return (
    <>
      <div aria-hidden className={`absolute inset-0 ${paused ? "city-paused" : ""}`}>
        <div ref={container} className="h-full w-full opacity-0 transition-opacity duration-1000" />
      </div>
      {failed && <div className="absolute inset-0 bg-cover bg-center" style={{ backgroundImage: "url(/surat-roads.svg)" }} />}
      {paused !== null && <button
        aria-label={paused ? "Play the city animation" : "Pause the city animation"}
        onClick={() => {
          pausedNow.current = !paused;
          setPaused(!paused);
        }}
        className="absolute right-3 top-3 z-10 grid size-11 place-items-center rounded-full bg-white/70 transition-colors hover:bg-white"
      >
        <svg viewBox="0 0 24 24" aria-hidden className="size-5 fill-ink">
          <path d={paused ? "M7 4.5v15l12-7.5z" : "M6 5h4v14H6zM14 5h4v14h-4z"} />
        </svg>
      </button>}
    </>
  );
}
