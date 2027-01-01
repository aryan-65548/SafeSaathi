"use client";
import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/app/context/AuthContext";
import ReportsLoading from "@/components/ReportsLoading";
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
      className={`btn justify-between px-4 font-medium max-sm:flex-1 ${mine ? "bg-mint" : "btn-plain"}`}
    >
      {name} <span className={mine ? "" : "text-muted"}>{count}</span>
    </button>
  );

  return (
    <li className="grid gap-x-8 gap-y-3 py-6 sm:grid-cols-[minmax(0,1fr)_10rem] lg:grid-cols-[11rem_minmax(0,1fr)_10rem]">
      <div className="max-lg:sm:col-span-2">
        <h3 className="text-lg font-semibold leading-snug">{categoryName(report.category)}</h3>
        <p className="text-sm text-muted">{incidentTime(report.occurred_at)}</p>
      </div>
      <p className="max-w-prose whitespace-pre-line break-words leading-relaxed">{readableText(report.redacted_text)}</p>
      <div className="flex gap-2 sm:row-span-2 sm:flex-col">
        {voteButton("upvote", "Seems right", report.upvotes, report.my_vote === 1)}
        {voteButton("downvote", "Doubtful", report.downvotes, report.my_vote === -1)}
      </div>
      <div className="flex flex-wrap items-center gap-x-5 lg:col-start-2">
        <Link href={`/map?lat=${report.lat}&lon=${report.lon}`} className="link-quiet">See on map</Link>
        <button onClick={download} disabled={downloading} className="link-quiet">
          {downloading ? "Downloading…" : "Download PDF"}
        </button>
      </div>
      <p aria-live="polite" className={problem ? "font-medium sm:col-span-2 lg:col-start-2" : "sr-only"}>{problem}</p>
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
    <section className="panel">
      <div className="grid gap-4 border-b border-line pb-6 sm:grid-cols-2 lg:grid-cols-[minmax(0,1fr)_15rem_15rem] lg:items-end">
        <h2 id="reports" className="heading scroll-mt-6 sm:max-lg:col-span-2 lg:pb-2">What people have reported</h2>
        <div>
          <label htmlFor="filter" className="label">Type of incident</label>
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
      {!matches && !failed && <div className="mt-3"><ReportsLoading count={6} /></div>}
      {matches && matches.length === 0 && (
        <p className="mt-6 text-muted">{wanted ? "No loaded reports match your search." : "No reports of this kind yet."}</p>
      )}
      {matches && matches.length > 0 && (
        <ul className="-mb-5 divide-y divide-line">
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
