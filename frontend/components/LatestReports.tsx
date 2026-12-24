"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/app/context/AuthContext";
import { categoryName, incidentTime } from "@/lib/format";

const REPORTING_API = process.env.NEXT_PUBLIC_REPORTING_API || "http://localhost:8003";

interface Report {
  id: number;
  category: string;
  redacted_text: string;
  occurred_at: string;
}

export default function LatestReports() {
  const { apiFetch } = useAuth();
  const [reports, setReports] = useState<Report[] | "loading" | "failed">("loading");

  useEffect(() => {
    let current = true;
    apiFetch(`${REPORTING_API}/incidents?limit=4`)
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(`Status ${res.status}`))))
      .then((data) => { if (current) setReports(data); })
      .catch(() => { if (current) setReports((shown) => (shown === "loading" ? "failed" : shown)); });
    return () => { current = false; };
  }, [apiFetch]);

  return (
    <section>
      <div className="flex flex-wrap items-baseline justify-between gap-x-6">
        <h2 className="text-2xl font-bold">Latest reports in Surat</h2>
        <Link href="/report" className="link">Report something</Link>
      </div>

      {reports === "loading" && <p className="mt-4 text-muted">Loading reports…</p>}
      {reports === "failed" && <p className="mt-4 text-muted">Reports can&apos;t be loaded right now.</p>}
      {Array.isArray(reports) && reports.length === 0 && <p className="mt-4 text-muted">No reports yet.</p>}
      {Array.isArray(reports) && reports.length > 0 && (
        <ul className="mt-3 divide-y divide-line border-y border-line">
          {reports.map((report) => (
            <li key={report.id} className="gap-6 py-4 sm:flex">
              <div className="shrink-0 sm:w-48">
                <p className="font-semibold">{categoryName(report.category)}</p>
                <p className="text-muted">{incidentTime(report.occurred_at)}</p>
              </div>
              <p className="mt-1 line-clamp-2 min-w-0 break-words sm:mt-0">{report.redacted_text}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
