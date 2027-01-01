"use client";
import { useEffect, useState } from "react";
import { canLocate, toFix, toProblem, type Fix, type LocationProblem } from "@/lib/location";
import { ROUTING_API, type Route } from "@/lib/routing";

/** The routing engine's answer to where someone is on their route. See ProgressResponse in its schemas.py. */
export interface Progress {
  status: "on_route" | "checking" | "weak_gps" | "off_route" | "arrived";
  step_index: number;
  distance_to_step_m: number;
  remaining_m: number;
  remaining_s: number;
  bearing: number;
  off_route_m: number | null;
  along_m: number | null;
}

/** What is known about the trip right now. */
export interface Live {
  fix: Fix | null;
  problem: LocationProblem | null;
  progress: Progress | null;
  /** The last update didn't reach the server. */
  unreachable: boolean;
}

const IDLE: Live = { fix: null, problem: null, progress: null, unreachable: false };
const UPDATE_MS = 3000;
const FIXES_KEPT = 5; // the most the server accepts

/**
 * Follows the device along `route`, or does nothing if it is null. Positions
 * stay in memory until the trip ends, and are sent without the login token.
 */
export function useNavigation(route: Route | null): Live {
  const [live, setLive] = useState(IDLE);

  useEffect(() => {
    if (!route || !canLocate()) return;
    const steps = route.steps.map(({ path_index, duration_s }) => ({ path_index, duration_s }));
    const recent: Fix[] = [];
    let along: number | null = null;
    let sentTime: number | null = null; // of the newest fix already sent
    let sending = false;
    let stopped = false;
    let watch = 0;
    let timer = 0;

    const stop = () => {
      stopped = true;
      window.clearInterval(timer);
      navigator.geolocation.clearWatch(watch);
    };

    const update = async () => {
      const newest = recent.at(-1);
      if (sending || stopped || !newest || newest.time === sentTime) return;
      sending = true;
      sentTime = newest.time;
      try {
        const res = await fetch(`${ROUTING_API}/route/progress`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            path: route.path,
            steps,
            fixes: recent.map(({ lat, lon, accuracy, time }) => ({
              lat, lon, accuracy_m: accuracy, age_s: Math.max(0, (Date.now() - time) / 1000)
            })),
            along_m: along
          }),
          signal: AbortSignal.timeout(10_000)
        });
        if (!res.ok) throw new Error(`Status ${res.status}`);
        const progress: Progress = await res.json();
        if (stopped) return;
        along = progress.along_m;
        setLive((shown) => ({ ...shown, progress, unreachable: false }));
        if (progress.status === "arrived") stop();
      } catch {
        sentTime = null; // so the next update tries again
        if (!stopped) setLive((shown) => ({ ...shown, unreachable: true }));
      } finally {
        sending = false;
      }
    };

    watch = navigator.geolocation.watchPosition(
      (position) => {
        const fix = toFix(position);
        if (stopped || fix.time === recent.at(-1)?.time) return;
        recent.push(fix);
        if (recent.length > FIXES_KEPT) recent.shift();
        setLive((shown) => ({ ...shown, fix, problem: null }));
        if (recent.length === 1) update();
      },
      (error) => { if (!stopped) setLive((shown) => ({ ...shown, problem: toProblem(error) })); },
      { enableHighAccuracy: true, timeout: 15_000, maximumAge: 0 }
    );
    timer = window.setInterval(update, UPDATE_MS);

    return () => {
      stop();
      setLive(IDLE);
    };
  }, [route]);

  return route && !canLocate() ? { ...IDLE, problem: "unavailable" } : live;
}

/** Stops the screen from turning off, which would also stop the GPS. Does nothing where that isn't supported. */
export function useScreenAwake(active: boolean) {
  useEffect(() => {
    if (!active || !("wakeLock" in navigator)) return;
    let lock: WakeLockSentinel | null = null;
    let stopped = false;
    // The browser drops the lock whenever the page is hidden
    const hold = async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const granted = await navigator.wakeLock.request("screen");
        if (stopped) granted.release();
        else lock = granted;
      } catch {
        // Refused, for example on low battery: navigation still works
      }
    };
    hold();
    document.addEventListener("visibilitychange", hold);
    return () => {
      stopped = true;
      document.removeEventListener("visibilitychange", hold);
      lock?.release();
    };
  }, [active]);
}
