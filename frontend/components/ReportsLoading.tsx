import React from "react";

/** Grey lines where reports will appear, so the page doesn't jump when they do. */
export default function ReportsLoading({ count }: { count: number }) {
  return (
    <div role="status" className="divide-y divide-line">
      <span className="sr-only">Loading reports…</span>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="space-y-3 py-5">
          <div className="skeleton h-5 w-32" />
          <div className="skeleton h-4 w-full max-w-md" />
        </div>
      ))}
    </div>
  );
}
