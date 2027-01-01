"use client";
import { useEffect, useState } from "react";
import { useAuth } from "@/app/context/AuthContext";

export const ROUTING_API = process.env.NEXT_PUBLIC_ROUTING_API || "http://localhost:8001";

/** Of latitude. A degree of longitude is shorter the further you are from the equator. */
export const METRES_PER_DEGREE = 111_320;

export type TimeOfDay = "day" | "evening" | "night";

export interface Place {
  name: string;
  lat: number;
  lon: number;
}

/** A turn, a change of street name, or the start or end of the route. */
export interface RouteStep {
  street: string;
  turn: "start" | "straight" | "left" | "right" | "uturn" | "arrive";
  bearing: number;
  distance_m: number;
  duration_s: number;
  /** Where the step begins in the route's `path`. */
  path_index: number;
  risk: number;
  lat: number;
  lon: number;
}

export interface Route {
  label: "fastest" | "balanced" | "safest";
  distance_m: number;
  eta_minutes: number;
  risk_score: number;
  path: [number, number][];
  steps: RouteStep[];
}

interface Geometry {
  type: "Polygon";
  coordinates: [number, number][][];
}

/** Between two [latitude, longitude] points. Accurate enough within a city. */
export function metresBetween([lat, lon]: [number, number], [toLat, toLon]: [number, number]) {
  const north = (toLat - lat) * METRES_PER_DEGREE;
  const east = (toLon - lon) * METRES_PER_DEGREE * Math.cos((lat * Math.PI) / 180);
  return Math.hypot(north, east);
}

/** One hexagon of the city. Risk goes from 0 to 1, where 1 is the riskiest area in Surat. */
export interface RiskCell {
  id: string;
  risk: number;
  geometry: Geometry;
}

interface HeatmapUpdate {
  cells: {
    h3_index: string;
    geometry: Geometry;
    scores: Partial<Record<TimeOfDay, { heatmap_score: number }>>;
  }[];
}

/** The routing engine's time of day in Surat now. The hours match its time_buckets.py. */
export function currentTimeOfDay(): TimeOfDay {
  const hour = new Date(Date.now() + 5.5 * 60 * 60 * 1000).getUTCHours();
  if (hour >= 6 && hour < 18) return "day";
  return hour >= 18 && hour < 22 ? "evening" : "night";
}

/** Risk for each area of Surat, kept up to date as new reports come in. */
export function useRiskCells(time: TimeOfDay) {
  const { apiFetch } = useAuth();
  const [loaded, setLoaded] = useState<{ time: TimeOfDay; cells: RiskCell[] } | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let current = true;
    apiFetch(`${ROUTING_API}/heatmap?min_lat=21.10&min_lon=72.75&max_lat=21.25&max_lon=72.90&resolution=8&time_bucket=${time}`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`Status ${res.status}`))))
      .then((data: { features: { geometry: Geometry; properties: { h3_index: string; risk_score: number } }[] }) => {
        if (!current) return;
        const cells = data.features.map(({ properties, geometry }) => ({ id: properties.h3_index, risk: properties.risk_score, geometry }));
        setLoaded({ time, cells });
        setFailed(false);
      })
      .catch(() => { if (current) setFailed(true); });
    return () => { current = false; };
  }, [time, apiFetch]);

  useEffect(() => {
    const socket = new WebSocket(`${ROUTING_API.replace(/^http/, "ws")}/ws/heatmap`);
    socket.onmessage = (event) => {
      const update: HeatmapUpdate = JSON.parse(event.data);
      setLoaded((shown) => {
        if (!shown) return shown;
        const changed = update.cells.flatMap((cell) => {
          const score = cell.scores[shown.time];
          return score ? [{ id: cell.h3_index, risk: score.heatmap_score, geometry: cell.geometry }] : [];
        });
        const ids = new Set(changed.map((cell) => cell.id));
        return { ...shown, cells: [...shown.cells.filter((cell) => !ids.has(cell.id)), ...changed] };
      });
    };
    return () => socket.close();
  }, []);

  // Never show one time of day's risk under another's name
  return { cells: loaded?.time === time ? loaded.cells : [], failed };
}
