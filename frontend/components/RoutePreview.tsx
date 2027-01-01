"use client";
import { useEffect } from "react";
import { FLIGHT_MS } from "@/components/RouteMap";
import { distance, instruction } from "@/lib/format";
import type { RouteStep } from "@/lib/routing";

/** The turn being shown, and whether to move on by itself. */
export interface Preview {
  index: number;
  playing: boolean;
}

interface Props {
  steps: RouteStep[];
  preview: Preview | null;
  onChange: (preview: Preview | null) => void;
}

/** Controls for flying along the route, one turn at a time. */
export default function RoutePreview({ steps, preview, onChange }: Props) {
  const last = steps.length - 1;

  useEffect(() => {
    if (!preview?.playing) return;
    const { index } = preview;
    const timer = setTimeout(
      () => onChange(index < last ? { index: index + 1, playing: true } : { index, playing: false }),
      FLIGHT_MS + 1000
    );
    return () => clearTimeout(timer);
  }, [preview, last, onChange]);

  if (last < 1) return null;
  if (!preview) {
    return (
      <button onClick={() => onChange({ index: 0, playing: true })} className="btn btn-primary shadow-float absolute bottom-16 left-3">
        Preview every turn
      </button>
    );
  }

  const { index, playing } = preview;
  const step = steps[index];
  const { arrow, words } = instruction(step);
  return (
    <section aria-label="Route preview" className="floating absolute bottom-16 left-3 right-3 max-w-md p-3 md:right-24">
      <div className="flex items-center gap-3">
        <span aria-hidden className="w-8 text-center text-3xl font-bold leading-none">{arrow}</span>
        <p aria-live="polite" className="min-w-0 flex-1">
          <span className="block font-semibold">{words}</span>
          <span className="text-muted">
            {index + 1} of {steps.length}{step.turn !== "arrive" && `, then ${distance(step.distance_m)}`}
          </span>
        </p>
      </div>
      <div className="mt-2 flex gap-2">
        <button className="btn btn-plain flex-1 px-2" disabled={index === 0} onClick={() => onChange({ index: index - 1, playing: false })}>Back</button>
        <button className="btn btn-primary flex-1 px-2" onClick={() => onChange({ index: index === last ? 0 : index, playing: !playing })}>
          {playing ? "Pause" : "Play"}
        </button>
        <button className="btn btn-plain flex-1 px-2" disabled={index === last} onClick={() => onChange({ index: index + 1, playing: false })}>Next</button>
        <button className="btn btn-plain flex-1 px-2" onClick={() => onChange(null)}>Close</button>
      </div>
    </section>
  );
}
