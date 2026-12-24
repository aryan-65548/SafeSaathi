"use client";
import React from "react";
import type { Route } from "@/lib/routing";

// The API's "fastest" route is the one with the least distance
const NAMES = { fastest: "Shortest", balanced: "In between", safest: "Safest" };

function distance(metres: number) {
  return metres < 1000 ? `${Math.max(10, Math.round(metres / 10) * 10)} m` : `${(metres / 1000).toFixed(1)} km`;
}

/** Roads without a name come back as their OpenStreetMap type, such as "living_street". */
function streetName(street: string) {
  return /^[a-z_ ]+$/.test(street) ? "Unnamed road" : street;
}

function comparison(route: Route, shortest: Route) {
  if (route === shortest) return "Most risk of these routes";
  const less = Math.round(100 * (1 - route.risk_score / shortest.risk_score));
  return `${less}% less risk, ${distance(route.distance_m - shortest.distance_m)} longer`;
}

interface Props {
  routes: Route[];
  selected: Route;
  onSelect: (label: Route["label"]) => void;
}

export default function RouteResults({ routes, selected, onSelect }: Props) {
  const shortest = routes.find((route) => route.label === "fastest") ?? routes[0];
  const safestFirst = [...routes].sort((a, b) => a.risk_score - b.risk_score);

  return (
    <section aria-label="Routes">
      <div className="divide-y divide-line border-y border-line">
        {safestFirst.map((route) => (
          <button
            key={route.label}
            onClick={() => onSelect(route.label)}
            aria-pressed={route === selected}
            className={`block w-full border-l-8 py-3 pl-4 pr-3 text-left ${
              route === selected ? "border-l-marigold bg-surface" : "border-l-transparent hover:bg-surface"
            }`}
          >
            <span className="flex items-baseline justify-between gap-4 text-lg font-semibold">
              <span>{routes.length === 1 ? "Best route" : NAMES[route.label]}</span>
              <span>{Math.max(1, Math.round(route.eta_minutes))} min</span>
            </span>
            <span className="flex items-baseline justify-between gap-4 text-muted">
              <span className={route.label === "safest" ? "font-semibold text-safe" : ""}>
                {routes.length === 1 ? "We found no clearly safer way" : comparison(route, shortest)}
              </span>
              <span className="shrink-0">{distance(route.distance_m)}</span>
            </span>
          </button>
        ))}
      </div>

      <details key={selected.label} className="mt-4">
        <summary className="py-2 font-semibold">Directions</summary>
        <ol className="divide-y divide-line">
          {selected.steps.map((step, i) => (
            <li key={i} className="py-2.5">
              <span className="flex justify-between gap-4">
                <span>{streetName(step.street)}</span>
                <span className="shrink-0 text-muted">{distance(step.distance_m)}</span>
              </span>
              {step.risk > 0.4 && (
                <span className="font-medium text-caution">{step.risk > 0.7 ? "High risk" : "Medium risk"}</span>
              )}
            </li>
          ))}
        </ol>
      </details>

      <p className="mt-4 text-muted">
        Risk comes from reported incidents. It can&apos;t promise that a street is safe.
      </p>
    </section>
  );
}
