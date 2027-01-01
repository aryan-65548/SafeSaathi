"use client";
import { useEffect, useRef } from "react";
import { LngLatBounds, Marker, type Map, Popup, type ExpressionSpecification, type GeoJSONSource } from "maplibre-gl";
import { directionArrow, dot, FIRST_LABEL_LAYER, FIRST_ROAD_LAYER, useMap } from "@/lib/map";
import type { Fix } from "@/lib/location";
import { METRES_PER_DEGREE, type Place, type RiskCell, type Route, type RouteStep } from "@/lib/routing";

const INK = "#14211d";
const DRAW_MS = 1400;
export const FLIGHT_MS = 2200;

export const RISK_OPACITY = 0.6;

// Highest first. The limits match the risk labels in the routing engine.
export const RISK_LEVELS = [
  { above: 0.7, name: "High", color: "#8f3d00" },
  { above: 0.4, name: "Medium", color: "#f08c00" },
  { above: 0.15, name: "Low", color: "#ffd75e" }
];

/** In words, for a risk from 0 to 1. */
export const riskName = (risk: number) => RISK_LEVELS.find(({ above }) => risk > above)?.name ?? "Very low";

const riskColor = [
  "step", ["get", "risk"], "transparent",
  ...[...RISK_LEVELS].reverse().flatMap(({ above, color }) => [above, color])
] as unknown as ExpressionSpecification;

/** The API gives latitude first, MapLibre wants longitude first. */
const lonLat = ([lat, lon]: [number, number]): [number, number] => [lon, lat];

const collection = (features: GeoJSON.Feature[]): GeoJSON.FeatureCollection => ({ type: "FeatureCollection", features });

export function addRiskLayer(map: Map) {
  map.addSource("risk", { type: "geojson", data: collection([]) });
  map.addLayer({
    id: "risk", type: "fill", source: "risk",
    paint: { "fill-color": riskColor, "fill-antialias": false, "fill-opacity": 0, "fill-opacity-transition": { duration: 700 } }
  }, FIRST_ROAD_LAYER);
}

export function showRisk(map: Map, cells: RiskCell[]) {
  map.getSource<GeoJSONSource>("risk")!.setData(collection(
    cells.map(({ id, risk, geometry }) => ({ type: "Feature", properties: { id, risk }, geometry }))
  ));
  map.setPaintProperty("risk", "fill-opacity", cells.length > 0 ? RISK_OPACITY : 0); // fades in
}

const routeLine = (route: Route): GeoJSON.Feature => ({
  type: "Feature",
  properties: { label: route.label },
  geometry: { type: "LineString", coordinates: route.path.map(lonLat) }
});

/** The area the person is probably in. */
function accuracyCircle({ lat, lon, accuracy }: Fix): GeoJSON.Feature {
  const north = accuracy / METRES_PER_DEGREE;
  const east = north / Math.cos((lat * Math.PI) / 180);
  const ring = Array.from({ length: 49 }, (_, i) => {
    const angle = (i % 48) * (Math.PI / 24);
    return [lon + east * Math.sin(angle), lat + north * Math.cos(angle)];
  });
  return { type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [ring] } };
}

/**
 * What the camera does while no step is shown. "overview" fits `view`, "follow"
 * stays with the person on their way, and "free" leaves the map where they put it.
 */
export type Camera = "overview" | "follow" | "free";

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

interface Props {
  cells: RiskCell[];
  routes: Route[];
  selected?: Route;
  start: Place | null;
  end: Place | null;
  linkedPlace: [number, number] | null;
  camera: Camera;
  /** The points an overview shows. */
  view: [number, number][];
  /** The turn to fly to. */
  step?: RouteStep;
  /** Where the person is. */
  position: Fix | null;
  /** The way they are going, in degrees clockwise from north. */
  bearing?: number;
  onSelectRoute: (label: Route["label"]) => void;
  onSelectStep: (index: number) => void;
  /** The person moved the map themselves. */
  onTouch: () => void;
}

export default function RouteMap(props: Props) {
  const { cells, routes, selected, start, end, linkedPlace, camera, view, step, position, bearing } = props;
  const { container, map, failed } = useMap(13);
  const latest = useRef(props); // so the map's listeners are added only once
  useEffect(() => { latest.current = props; });

  useEffect(() => {
    if (!map) return;
    for (const id of ["accuracy", "other-routes", "turns"]) map.addSource(id, { type: "geojson", data: collection([]) });
    map.addSource("route", { type: "geojson", data: collection([]), lineMetrics: true });

    addRiskLayer(map);

    map.addLayer({
      id: "accuracy", type: "fill", source: "accuracy", paint: { "fill-color": INK, "fill-opacity": 0.15 }
    }, FIRST_LABEL_LAYER);

    const round = { "line-cap": "round", "line-join": "round" } as const;
    map.addLayer({
      id: "other-routes", type: "line", source: "other-routes", layout: round,
      paint: { "line-color": "#55635d", "line-width": 5, "line-dasharray": [0.4, 1.8] }
    }, FIRST_LABEL_LAYER);
    map.addLayer({ id: "route-edge", type: "line", source: "route", layout: round, paint: { "line-width": 12 } }, FIRST_LABEL_LAYER);
    map.addLayer({ id: "route", type: "line", source: "route", layout: round, paint: { "line-width": 7 } }, FIRST_LABEL_LAYER);
    map.addLayer({
      id: "turns", type: "circle", source: "turns", minzoom: 13,
      paint: { "circle-radius": 5, "circle-color": "#fff", "circle-stroke-color": INK, "circle-stroke-width": 2.5 }
    }, FIRST_LABEL_LAYER);

    map.on("click", "turns", (e) => latest.current.onSelectStep(e.features![0].properties.index));
    map.on("click", "other-routes", (e) => {
      if (map.queryRenderedFeatures(e.point, { layers: ["turns"] }).length > 0) return;
      latest.current.onSelectRoute(e.features![0].properties.label);
    });
    for (const layer of ["turns", "other-routes"]) {
      map.on("mouseenter", layer, () => { map.getCanvas().style.cursor = "pointer"; });
      map.on("mouseleave", layer, () => { map.getCanvas().style.cursor = ""; });
    }
    for (const event of ["mousedown", "touchstart", "wheel"] as const) map.on(event, () => latest.current.onTouch());
  }, [map]);

  useEffect(() => {
    if (map) showRisk(map, cells);
  }, [map, cells]);

  // The routes not chosen, until the trip starts
  const choosing = camera === "overview";
  useEffect(() => {
    if (!map) return;
    const others = choosing ? routes.filter((route) => route !== selected) : [];
    map.getSource<GeoJSONSource>("other-routes")!.setData(collection(others.map(routeLine)));
  }, [map, routes, selected, choosing]);

  // Draws the chosen route from start to end
  useEffect(() => {
    if (!map) return;
    map.getSource<GeoJSONSource>("route")!.setData(collection(selected ? [routeLine(selected)] : []));
    map.getSource<GeoJSONSource>("turns")!.setData(collection([]));
    if (!selected) return;

    const drawTo = (share: number) => {
      for (const [layer, color] of [["route-edge", "#fff"], ["route", INK]]) {
        map.setPaintProperty(layer, "line-gradient", ["step", ["line-progress"], color, share, share < 1 ? "transparent" : color]);
      }
    };
    const began = performance.now();
    let frame = 0;
    const draw = (now: number) => {
      const share = reducedMotion() ? 1 : Math.min(Math.max((now - began) / DRAW_MS, 0.001), 1);
      drawTo(share);
      if (share < 1) {
        frame = requestAnimationFrame(draw);
        return;
      }
      map.getSource<GeoJSONSource>("turns")!.setData(collection(selected.steps.map(({ lat, lon }, index) => ({
        type: "Feature", properties: { index }, geometry: { type: "Point", coordinates: [lon, lat] }
      }))));
    };
    draw(began);
    return () => cancelAnimationFrame(frame);
  }, [map, selected]);

  useEffect(() => {
    if (!map) return;
    const markers = [start && { place: start, fill: "#fff" }, end && { place: end, fill: INK }]
      .filter((marker) => marker !== null)
      .map(({ place, fill }) => new Marker({ element: dot(fill, place.name) }).setLngLat([place.lon, place.lat]).addTo(map));
    return () => markers.forEach((marker) => marker.remove());
  }, [map, start, end]);

  useEffect(() => {
    if (!map || !linkedPlace) return;
    const popup = new Popup({ offset: 14, closeButton: false }).setText("An incident was reported around here. The exact place is hidden.");
    const marker = new Marker({ element: dot("#9be8c8", "Reported incident") }).setLngLat(lonLat(linkedPlace)).setPopup(popup).addTo(map);
    return () => { marker.remove(); };
  }, [map, linkedPlace]);

  useEffect(() => {
    if (!map) return;
    map.getSource<GeoJSONSource>("accuracy")!.setData(collection(position ? [accuracyCircle(position)] : []));
    if (!position) return;
    const marker = new Marker({ element: dot("#9be8c8", "You are here", "map-me") }).setLngLat([position.lon, position.lat]).addTo(map);
    return () => { marker.remove(); };
  }, [map, position]);

  // The camera: down at street level for a step, or everything from above
  useEffect(() => {
    if (!map) return;
    if (step) {
      const at: [number, number] = [step.lon, step.lat];
      const arrow = new Marker({ element: directionArrow(), rotation: step.bearing, rotationAlignment: "map", pitchAlignment: "map" })
        .setLngLat(at).addTo(map);
      // Above the middle, clear of the preview controls
      map.flyTo({ center: at, zoom: 17.5, pitch: 55, bearing: step.bearing, offset: [0, -50], duration: FLIGHT_MS });
      return () => { arrow.remove(); };
    }
    if (camera !== "overview" || view.length === 0) return;
    const bounds = view.reduce((all, point) => all.extend(lonLat(point)), new LngLatBounds());
    // Clear of the risk key, the zoom buttons and the preview button
    const padding = { top: 76, right: 80, bottom: 90, left: 44 };
    map.fitBounds(bounds, { padding, maxZoom: 16, pitch: 0, bearing: 0 });
  }, [map, step, view, camera]);

  // Or along with the person
  useEffect(() => {
    if (!map || !position || step || camera !== "follow") return;
    map.easeTo({
      center: [position.lon, position.lat],
      zoom: 17,
      pitch: 45,
      offset: [0, 60], // shows more of what is ahead
      duration: 1000,
      ...(bearing !== undefined && { bearing })
    });
  }, [map, position, bearing, step, camera]);

  return (
    <>
      <div ref={container} className="h-full w-full" />
      {failed && (
        <p className="absolute inset-0 bg-surface p-8 pt-28">The map can&apos;t be loaded. Routes and directions still work.</p>
      )}
    </>
  );
}
