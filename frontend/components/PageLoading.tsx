import React from "react";
import Logo from "@/components/Logo";

/** Fills the screen until we know who is signed in. */
export default function PageLoading() {
  return (
    <div role="status" className="grid min-h-full place-content-center justify-items-center gap-3 p-8">
      <Logo className="logo-live" />
      <p className="text-muted">Loading…</p>
    </div>
  );
}
