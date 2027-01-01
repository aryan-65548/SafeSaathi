"use client";
import { useEffect, useRef, useState } from "react";
import Directions from "@/components/Directions";
import { riskName } from "@/components/RouteMap";
import { distance, instruction } from "@/lib/format";
import { LOCATION_PROBLEMS } from "@/lib/location";
import type { Live } from "@/lib/navigation";
import { metresBetween, type Place, type Route, type RouteStep } from "@/lib/routing";

/** What the person should know about their position, if anything. */
function positionNotice({ fix, problem, progress, unreachable }: Live) {
  if (progress?.status === "arrived") return null;
  if (problem) return `${LOCATION_PROBLEMS[problem]} Use Back and Next to go through the directions.`;
  if (!fix) return "Finding your location…";
  if (unreachable) return "We can't update your progress. Check your connection, or use Back and Next.";
  if (progress?.status === "weak_gps") return "The GPS signal is weak, so the directions are waiting for a better one.";
  if (progress?.status === "off_route") return `You're about ${distance(progress.off_route_m ?? 0)} from this route.`;
  return null;
}

interface CardProps {
  steps: RouteStep[];
  /** The step to show. */
  index: number;
  live: Live;
  /** The person chose this step themselves, so it may not be their next one. */
  browsing: boolean;
  onReplan: () => void;
}

/** The next turn, over the top of the map. */
export function TurnCard({ steps, index, live, browsing, onReplan }: CardProps) {
  const card = useRef<HTMLElement>(null);
  const { arrow, words } = instruction(steps[index]);
  const { progress } = live;
  const notice = positionNotice(live);

  // The button that opened this screen is gone
  useEffect(() => { card.current?.focus(); }, []);

  let when = index > 0 ? `After ${distance(steps[index - 1].distance_m)}` : "";
  if (progress && !browsing) {
    if (progress.status === "arrived") when = "";
    else when = progress.distance_to_step_m < 15 ? "Now" : `In ${distance(progress.distance_to_step_m)}`;
  }

  return (
    <section
      ref={card}
      tabIndex={-1}
      aria-label="Next turn"
      className="absolute left-3 right-18 top-3 floating max-w-md overflow-hidden outline-none"
    >
      <div className="flex items-center gap-4 bg-ink p-4 text-white">
        <span aria-hidden className="w-10 shrink-0 text-center text-4xl font-bold leading-none text-mint">{arrow}</span>
        <div className="min-w-0">
          {when && <p className="text-2xl font-bold leading-tight">{when}</p>}
          {/* Only the instruction is read aloud, not every change of distance */}
          <p aria-live="polite" className="text-lg font-semibold leading-snug">{words}</p>
        </div>
      </div>
      <p aria-live="polite" className={notice ? "px-4 py-3" : ""}>{notice}</p>
      {progress?.status === "off_route" && (
        <div className="px-4 pb-4">
          <button onClick={onReplan} className="btn btn-plain w-full">Find a new route from here</button>
        </div>
      )}
    </section>
  );
}

const clock = (time: number) => new Date(time).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });

interface PanelProps extends Omit<CardProps, "onReplan"> {
  route: Route;
  /** Such as "Safest route". */
  name: string;
  destination: Place;
  onShowStep: (index: number) => void;
  onBackToRoutes: () => void;
  onEnd: () => void;
}

/** The trip as a whole, below the map on phones and beside it on wide screens. */
export function TripPanel({ route, name, destination, steps, index, live, browsing, onShowStep, onBackToRoutes, onEnd }: PanelProps) {
  const { progress } = live;
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 15_000);
    return () => clearInterval(timer);
  }, []);

  // Without a position, what is left after the step on screen
  const ahead = steps.slice(index);
  const metres = progress?.remaining_m ?? ahead.reduce((sum, step) => sum + step.distance_m, 0);
  const seconds = progress?.remaining_s ?? ahead.reduce((sum, step) => sum + step.duration_s, 0);

  const arrived = progress?.status === "arrived";
  const averageRisk = route.distance_m > 0 ? route.risk_score / (route.distance_m / 1000) : 0;
  // Following someone, `index` is the turn ahead, so they are still on the step before it
  const stretch = progress && !browsing ? steps[index - 1] : steps[index];
  const gap = metresBetween(route.path[route.path.length - 1], [destination.lat, destination.lon]);

  return (
    <section
      aria-label="Your trip"
      className="max-h-[45dvh] shrink-0 overflow-y-auto bg-white p-5 lg:order-first lg:max-h-none lg:w-96 lg:p-6"
    >
      <h1 className="text-lg font-semibold leading-tight">To {destination.name}</h1>
      <p className="text-lg">
        {arrived ? (
          <span className="text-xl font-bold">You&apos;ve reached the end of the route</span>
        ) : (
          <>
            <span className="mr-1 text-3xl font-bold tracking-tight">{Math.max(1, Math.round(seconds / 60))} min</span>
            {` ${distance(metres)}, arrive ${clock(now + seconds * 1000)}`}
          </>
        )}
      </p>
      {!arrived && <p className="text-sm text-muted">Estimated for driving, without live traffic.</p>}
      {gap > 30 && index === steps.length - 1 && (
        <p className="mt-2">The route ends about {distance(gap)} from {destination.name}.</p>
      )}

      <div className="mt-4 grid grid-cols-2 gap-2">
        <button className="btn btn-plain px-2" disabled={index === 0} onClick={() => onShowStep(index - 1)}>Back</button>
        <button className="btn btn-plain px-2" disabled={index === steps.length - 1} onClick={() => onShowStep(index + 1)}>Next</button>
        <button className="btn btn-plain px-2 lg:order-last lg:col-span-2" onClick={onBackToRoutes}>All routes</button>
        <button className="btn btn-primary px-2 lg:col-span-2" onClick={onEnd}>End trip</button>
      </div>

      <p className="mt-3">
        <span className="font-semibold">{name}.</span>{" "}
        {`${riskName(averageRisk)} reported risk on average. That can't promise a street is safe.`}
      </p>
      {!arrived && stretch.risk > 0.4 && (
        <p className="mt-1 font-medium text-caution">{riskName(stretch.risk)} reported risk on this stretch</p>
      )}

      {/* On phones the SOS button covers the bottom right corner */}
      <div className="max-lg:pb-16">
        <Directions steps={steps} shown={index} onSelect={onShowStep} />
      </div>
    </section>
  );
}
