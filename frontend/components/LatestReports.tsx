"use client";
import React, { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useAuth } from "@/app/context/AuthContext";
import ReportsLoading from "@/components/ReportsLoading";
import { categoryName, incidentTime, readableText } from "@/lib/format";
import { REPORTING_API, type Report } from "@/lib/reports";

// MapLibre needs a browser, so the map can't be rendered on the server
const LatestReportsMap = dynamic(() => import("@/components/LatestReportsMap"), { ssr: false });

const NONE: Report[] = [];

export default function LatestReports() {
  const { apiFetch } = useAuth();
  const [reports, setReports] = useState<Report[] | "loading" | "failed">("loading");
  const mapBox = useRef<HTMLDivElement>(null);
  const [nearMap, setNearMap] = useState(false);

  // On phones the map is far down the page, so it waits until someone scrolls to it
  useEffect(() => {
    const watcher = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      setNearMap(true);
      watcher.disconnect();
    });
    watcher.observe(mapBox.current!);
    return () => watcher.disconnect();
  }, []);

  useEffect(() => {
    let current = true;
    apiFetch(`${REPORTING_API}/incidents?limit=3`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`Status ${res.status}`))))
      .then((data) => { if (current) setReports(data); })
      .catch(() => { if (current) setReports((shown) => (shown === "loading" ? "failed" : shown)); });
    return () => { current = false; };
  }, [apiFetch]);

  return (
    <section className="panel flex flex-col lg:h-full">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6">
        <h2 className="heading">Latest reports in Surat</h2>
        <Link href="/report#reports" className="link">See all reports</Link>
      </div>

      {/* Takes the height the reports leave, so a short list has no gap below it */}
      <div ref={mapBox} className="relative isolate mt-4 min-h-80 flex-1 overflow-hidden rounded-xl bg-surface">
        <div className="absolute inset-0">
          {nearMap && <LatestReportsMap reports={Array.isArray(reports) ? reports : NONE} />}
        </div>
      </div>

      {reports === "loading" && <div className="mt-3"><ReportsLoading count={3} /></div>}
      {reports === "failed" && <p className="mt-4 text-muted">Reports can&apos;t be loaded right now.</p>}
      {Array.isArray(reports) && reports.length === 0 && <p className="mt-4 text-muted">No reports yet.</p>}
      {Array.isArray(reports) && reports.length > 0 && (
        <ul className="-mb-4 mt-3 divide-y divide-line">
          {reports.map((report) => (
            <li key={report.id} className="gap-3 py-4 sm:flex">
              <span aria-hidden className="map-dot m-1 shrink-0 bg-mint max-sm:hidden" />
              <div className="shrink-0 sm:w-44">
                <p className="font-semibold">{categoryName(report.category)}</p>
                <p className="text-sm text-muted">{incidentTime(report.occurred_at)}</p>
              </div>
              <p className="mt-1 line-clamp-2 min-w-0 break-words sm:mt-0">{readableText(report.redacted_text)}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
