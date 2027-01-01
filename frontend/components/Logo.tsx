import React from "react";

export const RINGS =
  "M36.5 15.6A17 17 0 0 0 15.6 36.5M27.5 48.4A17 17 0 0 0 48.4 27.5M45.5 6.9A28.5 28.5 0 0 0 4.5 39.4M18.5 57.1A28.5 28.5 0 0 0 59.5 24.6";

/** The logo and name: you are the dot, with rings around you like a live location. app/icon.svg is the same. */
export default function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`flex items-center gap-2.5 text-xl font-bold tracking-tight ${className}`}>
      <svg viewBox="-1 -1 66 66" aria-hidden className="size-9 shrink-0">
        <path
          d={RINGS}
          fill="none"
          stroke="currentColor"
          strokeWidth="7.5"
          strokeLinecap="round"
        />
        <circle cx="32" cy="32" r="7.5" fill="#ff8a5c" />
      </svg>
      SafeSaathi
    </span>
  );
}
