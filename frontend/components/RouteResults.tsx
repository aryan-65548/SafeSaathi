"use client";
import React from "react";
import Directions from "@/components/Directions";
import { distance } from "@/lib/format";
import type { Route } from "@/lib/routing";

// The API's "fastest" route is the one with the least distance
const NAMES = { fastest: "Shortest", balanced: "In between", safest: "Safest" };

export const routeName = (route: Route, routes: Route[]) => (routes.length === 1 ? "Best route" : NAMES[route.label]);

function comparison(route: Route, shortest: Route) {
  if (route === shortest) return "Most risk of these routes";
  const less = Math.round(100 * (1 - route.risk_score / shortest.risk_score));
  return `${less}% less risk, ${distance(route.distance_m - shortest.distance_m)} longer`;
}

interface Props {
  routes: Route[];
  selected: Route;
  /** The turn shown on the map, if any. */
  step?: number;
  onSelect: (label: Route["label"]) => void;
  onSelectStep: (index: number) => void;
  onStart: () => void;
}

export default function RouteResults({ routes, selected, step: shown, onSelect, onSelectStep, onStart }: Props) {
  const shortest = routes.find((route) => route.label === "fastest") ?? routes[0];
  const safestFirst = [...routes].sort((a, b) => a.risk_score - b.risk_score);

  return (
    <section aria-label="Routes">
      <div className="space-y-2">
        {safestFirst.map((route) => (
          <button
            key={route.label}
            onClick={() => onSelect(route.label)}
            aria-pressed={route === selected}
            className={`block w-full rounded-xl px-4 py-3.5 text-left transition-colors ${
              route === selected ? "bg-mint" : "bg-surface hover:bg-line"
            }`}
          >
            <span className="flex items-baseline justify-between gap-4 text-lg font-semibold">
              <span>{routeName(route, routes)}</span>
              <span>{Math.max(1, Math.round(route.eta_minutes))} min</span>
            </span>
            <span className={`mt-0.5 flex items-baseline justify-between gap-4 ${route === selected ? "" : "text-muted"}`}>
              <span className={route.label === "safest" ? "font-semibold" : ""}>
                {routes.length === 1 ? "We found no clearly safer way" : comparison(route, shortest)}
              </span>
              <span className="shrink-0">{distance(route.distance_m)}</span>
            </span>
          </button>
        ))}
      </div>

      {selected.steps.length > 1 && (
        <button onClick={onStart} className="btn btn-primary mt-4 min-h-13 w-full text-lg">Get started</button>
      )}

      <Directions key={selected.label} steps={selected.steps} shown={shown} onSelect={onSelectStep} />

      <p className="mt-4 text-sm text-muted">
        Risk comes from reported incidents. It can&apos;t promise that a street is safe.
      </p>
    </section>
  );
}
