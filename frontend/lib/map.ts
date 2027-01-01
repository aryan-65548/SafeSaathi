"use client";
import { useEffect, useRef, useState } from "react";
import { AttributionControl, Map, NavigationControl, setWorkerUrl, type StyleSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";

setWorkerUrl(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).toString());

const SURAT_CENTER: [number, number] = [72.8311, 21.1702]; // longitude first, as everywhere in MapLibre

/** OpenStreetMap data drawn by OpenFreeMap, which needs no key. */
const STYLE_URL = "https://tiles.openfreemap.org/styles/liberty";

/** Risk colours go under this layer, so streets, buildings and names stay readable on top. */
export const FIRST_ROAD_LAYER = "tunnel_motorway_link_casing";

/** Routes go under this layer, so they don't hide the names of shops and streets. */
export const FIRST_LABEL_LAYER = "waterway_line_label";

const MAIN_ROAD = /^(road|bridge|tunnel)_(motorway|trunk_primary|secondary_tertiary|link|motorway_link)$/;

/** Shows every named shop and place, and makes main roads white: their usual yellow looks like a risk colour. */
function adaptStyle(style: StyleSpecification): StyleSpecification {
  const layers = style.layers.map((layer) => {
    if (layer.type === "line" && MAIN_ROAD.test(layer.id)) {
      return { ...layer, paint: { ...layer.paint, "line-color": "#fff" } };
    }
    if (layer.type === "symbol" && /^poi_r\d+$/.test(layer.id)) {
      const named = ["all", layer.filter, ["has", "name"], ["!", ["in", ["get", "class"], ["literal", ["gate", "lift_gate"]]]]];
      return { ...layer, minzoom: (layer.minzoom ?? 15) - 1, filter: named as typeof layer.filter };
    }
    return layer;
  });
  return { ...style, layers };
}

/** A map of Surat inside `container`. `map` is null until layers can be added to it. */
export function useMap(zoom: number) {
  const container = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<Map | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let created: Map;
    try {
      created = new Map({ container: container.current!, center: SURAT_CENTER, zoom, maxZoom: 19, attributionControl: false });
    } catch {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- only known by trying: the browser has no WebGL
      setFailed(true);
      return;
    }
    let ready = false;
    created.on("style.load", () => {
      ready = true;
      setFailed(false);
      setMap(created);
    });
    // Later errors are single tiles, which leave the rest of the map usable
    created.on("error", () => { if (!ready) setFailed(true); });
    created.addControl(new AttributionControl(), "bottom-left"); // the SOS button is on the right
    created.addControl(new NavigationControl({ visualizePitch: true }), "top-right");
    created.setStyle(STYLE_URL, { transformStyle: (_, next) => adaptStyle(next) });
    return () => {
      setMap(null);
      created.remove();
    };
  }, [zoom]);

  return { container, map, failed };
}

/** A round marker, for `new Marker({ element })`. */
export function dot(fill: string, title: string, className = "map-dot") {
  const element = document.createElement("div");
  element.className = className;
  element.style.background = fill;
  element.title = title;
  return element;
}

/** Lies flat on the map and points the way you go after a turn. */
export function directionArrow() {
  const element = document.createElement("div");
  element.innerHTML = `<svg width="52" height="52" viewBox="0 0 52 52" aria-hidden="true">
    <path d="M26 4 46 46 26 36 6 46Z" fill="#9be8c8" stroke="#14211d" stroke-width="4" stroke-linejoin="round"/></svg>`;
  return element;
}
