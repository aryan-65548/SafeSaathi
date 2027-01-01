/** One GPS reading. */
export interface Fix {
  lat: number;
  lon: number;
  /** In metres: the true position is probably within this distance. */
  accuracy: number;
  /** When it was measured, in milliseconds since 1970. */
  time: number;
}

export type LocationProblem = "denied" | "timeout" | "unavailable";

export const LOCATION_PROBLEMS: Record<LocationProblem, string> = {
  denied: "SafeSaathi isn't allowed to use your location. You can change that in your browser's settings.",
  timeout: "Finding your location took too long.",
  unavailable: "This device can't find your location right now."
};

/** Browsers only share a location with secure pages, meaning https or localhost. */
export const canLocate = () => window.isSecureContext && "geolocation" in navigator;

export const toFix = ({ coords, timestamp }: GeolocationPosition): Fix => ({
  lat: coords.latitude,
  lon: coords.longitude,
  accuracy: coords.accuracy,
  time: timestamp
});

export function toProblem({ code }: GeolocationPositionError): LocationProblem {
  if (code === 1) return "denied";
  return code === 3 ? "timeout" : "unavailable";
}

/** Where the device is now, or why that isn't known. Asks for permission the first time. */
export function locate(): Promise<Fix | LocationProblem> {
  return new Promise((resolve) => {
    if (!canLocate()) return resolve("unavailable");
    navigator.geolocation.getCurrentPosition(
      (position) => resolve(toFix(position)),
      (error) => resolve(toProblem(error)),
      { enableHighAccuracy: true, timeout: 10_000 }
    );
  });
}
