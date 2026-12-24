"use client";
import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/app/context/AuthContext";
import { refusalReason } from "@/lib/errors";
import { categoryName, incidentTime, readableText } from "@/lib/format";
import { CATEGORIES, REPORTING_API, type Report } from "@/lib/reports";

const PAGE_SIZE = 50;

function FeedItem({ report, onChange }: { report: Report; onChange: (report: Report) => void }) {
  const { apiFetch } = useAuth();
  const [downloading, setDownloading] = useState(false);
  const [problem, setProblem] = useState("");

  const vote = async (type: "upvote" | "downvote") => {
    setProblem("");
    try {
      const res = await apiFetch(`${REPORTING_API}/incidents/${report.id}/${type}`, { method: "POST" });
      if (!res.ok) return setProblem(await refusalReason(res, "We couldn't save your answer."));
      const { upvotes, downvotes, my_vote } = await res.json();
      onChange({ ...report, upvotes, downvotes, my_vote });
    } catch {
      setProblem("We couldn't reach the server.");
    }
  };

  const download = async () => {
    setDownloading(true);
    setProblem("");
    try {
      const res = await apiFetch(`${REPORTING_API}/incidents/${report.id}/pdf`);
      if (!res.ok) throw new Error(`Status ${res.status}`);
      const url = URL.createObjectURL(await res.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = `safesaathi_report_${report.id}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setProblem("We couldn't download the PDF.");
    } finally {
      setDownloading(false);
    }
  };

  const voteButton = (type: "upvote" | "downvote", name: string, count: number, mine: boolean) => (
    <button
      onClick={() => vote(type)}
      aria-pressed={mine}
      className={`min-h-11 rounded-md border px-3 font-medium ${
        mine ? "border-ink bg-marigold" : "border-field hover:bg-surface"
      }`}
    >
      {name} <span className={mine ? "" : "text-muted"}>{count}</span>
    </button>
  );

  return (
    <li className="py-5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6">
        <h3 className="text-lg font-semibold">{categoryName(report.category)}</h3>
        <p className="text-muted">{incidentTime(report.occurred_at)}</p>
      </div>
      <p className="mt-1 whitespace-pre-line break-words">{readableText(report.redacted_text)}</p>
      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2">
        <span className="flex gap-2">
          {voteButton("upvote", "Seems right", report.upvotes, report.my_vote === 1)}
          {voteButton("downvote", "Doubtful", report.downvotes, report.my_vote === -1)}
        </span>
        <Link href={`/map?lat=${report.lat}&lon=${report.lon}`} className="link">See on map</Link>
        <button onClick={download} disabled={downloading} className="link">
          {downloading ? "Downloading…" : "Download PDF"}
        </button>
      </div>
      <p aria-live="polite" className={problem ? "mt-2 font-medium" : ""}>{problem}</p>
    </li>
  );
}

/** Reports from everyone, newest first. A new `refresh` value loads the list again. */
export default function ReportFeed({ refresh }: { refresh: number }) {
  const { apiFetch } = useAuth();
  const [reports, setReports] = useState<Report[] | null>(null); // null = loading
  const [hasMore, setHasMore] = useState(false);
  const [failed, setFailed] = useState(false);
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const latest = useRef(0); // ignores answers to an earlier filter

  // apiFetch changes whenever the login is renewed, which must not reload the list
  const request = useRef(apiFetch);
  useEffect(() => {
    request.current = apiFetch;
  }, [apiFetch]);

  const load = useCallback(async (olderThan?: number) => {
    const number = ++latest.current;
    const params = new URLSearchParams({ limit: String(PAGE_SIZE) });
    if (olderThan) params.set("before", String(olderThan));
    if (category) params.set("category", category);
    try {
      const res = await request.current(`${REPORTING_API}/incidents?${params}`);
      if (!res.ok) throw new Error(`Status ${res.status}`);
      const page: Report[] = await res.json();
      if (number !== latest.current) return;
      setReports((shown) => (olderThan && shown ? [...shown, ...page] : page));
      setHasMore(page.length === PAGE_SIZE);
      setFailed(false);
    } catch {
      if (number === latest.current) setFailed(true);
    }
  }, [category]);

  useEffect(() => {
    load();
  }, [load, refresh]);

  const wanted = search.trim().toLowerCase();
  const matches = reports?.filter((report) =>
    `${categoryName(report.category)} ${readableText(report.redacted_text)}`.toLowerCase().includes(wanted)
  );

  return (
    <section>
      <h2 id="reports" className="scroll-mt-4 text-2xl font-bold">What people have reported</h2>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="filter" className="label">Show</label>
          <select
            id="filter"
            className="field"
            value={category}
            onChange={(e) => {
              setReports(null);
              setHasMore(false);
              setCategory(e.target.value);
            }}
          >
            <option value="">All types</option>
            {CATEGORIES.map((value) => <option key={value} value={value}>{categoryName(value)}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="search" className="label">Search the reports below</label>
          <input id="search" type="search" className="field" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
      </div>

      {failed && (
        <p role="alert" className="notice mt-6 border-ink">
          Reports can&apos;t be loaded right now.{" "}
          <button className="link" onClick={() => { setFailed(false); load(); }}>Try again</button>
        </p>
      )}
      {!matches && !failed && <p className="mt-6 text-muted">Loading reports…</p>}
      {matches && matches.length === 0 && (
        <p className="mt-6 text-muted">{wanted ? "No loaded reports match your search." : "No reports of this kind yet."}</p>
      )}
      {matches && matches.length > 0 && (
        <ul className="mt-5 divide-y divide-line border-y border-line">
          {matches.map((report) => (
            <FeedItem
              key={report.id}
              report={report}
              onChange={(changed) =>
                setReports((shown) => shown && shown.map((other) => (other.id === changed.id ? changed : other)))
              }
            />
          ))}
        </ul>
      )}
      {hasMore && reports && (
        <button onClick={() => load(reports[reports.length - 1].id)} className="btn btn-plain mt-5 w-full">
          Show older reports
        </button>
      )}
    </section>
  );
}
