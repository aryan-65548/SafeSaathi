"use client";
import { distance, instruction } from "@/lib/format";
import type { RouteStep } from "@/lib/routing";

interface Props {
  steps: RouteStep[];
  /** The step shown on the map, if any. */
  shown?: number;
  onSelect: (index: number) => void;
}

/** Every step of a route. Choosing one shows it on the map. */
export default function Directions({ steps, shown, onSelect }: Props) {
  return (
    <details className="mt-3">
      <summary className="min-h-11 py-2 font-semibold">Directions</summary>
      <ol className="divide-y divide-line">
        {steps.map((step, i) => {
          const { arrow, words } = instruction(step);
          return (
            <li key={i}>
              <button
                onClick={() => onSelect(i)}
                aria-current={i === shown ? "step" : undefined}
                className={`flex w-full gap-3 rounded-lg px-2 py-2.5 text-left ${i === shown ? "bg-mint" : "hover:bg-surface"}`}
              >
                <span aria-hidden className="w-5 shrink-0 text-center font-bold">{arrow}</span>
                <span className="flex-1">
                  {words}
                  {step.risk > 0.4 && (
                    <span className={`block font-medium ${i === shown ? "" : "text-caution"}`}>{step.risk > 0.7 ? "High risk" : "Medium risk"}</span>
                  )}
                </span>
                {step.turn !== "arrive" && <span className={`shrink-0 ${i === shown ? "" : "text-muted"}`}>{distance(step.distance_m)}</span>}
              </button>
            </li>
          );
        })}
      </ol>
    </details>
  );
}
