"use client";
import React, { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import { useAuth } from "@/app/context/AuthContext";
import VoiceInput from "@/components/VoiceInput";
import { refusalReason } from "@/lib/errors";
import { categoryName, readableText } from "@/lib/format";
import { CATEGORIES, REPORTING_API } from "@/lib/reports";
import { getCurrentLocation, type Location } from "@/lib/sos";

// MapLibre needs a browser, so the map can't be rendered on the server
const ReportMap = dynamic(() => import("@/components/ReportMap"), {
  ssr: false,
  loading: () => <div className="h-72 flex-1 rounded-xl bg-surface p-4 text-muted lg:h-auto">Loading the map…</div>
});

interface Submitted {
  category: string;
  category_confident: boolean;
  redacted_text: string;
}

function Confirmation({ report, onAnother }: { report: Submitted; onAnother: () => void }) {
  const heading = useRef<HTMLHeadingElement>(null);

  // The form it replaces is long, so the message could be out of sight
  useEffect(() => {
    heading.current?.focus();
  }, []);

  return (
    <div className="border-l-4 border-safe pl-5">
      <h2 ref={heading} tabIndex={-1} className="text-2xl font-bold outline-none">Report sent</h2>
      <p className="mt-2">Thank you. It will be added to the risk map shortly.</p>
      <p className="mt-4 font-semibold">{categoryName(report.category)}</p>
      {!report.category_confident && (
        <p className="text-muted">This is our best guess, as we couldn&apos;t tell from your description.</p>
      )}
      <p className="mt-4 font-semibold">What other people will read</p>
      <p className="whitespace-pre-line break-words">{readableText(report.redacted_text)}</p>
      <button onClick={onAnother} className="btn btn-plain mt-5">Send another report</button>
    </div>
  );
}

export default function ReportForm({ onSent }: { onSent: () => void }) {
  const { apiFetch } = useAuth();
  const [text, setText] = useState("");
  const [location, setLocation] = useState<Location | null>(null);
  const [locating, setLocating] = useState(false);
  const [locationProblem, setLocationProblem] = useState("");
  const [category, setCategory] = useState(""); // empty = detect from the text
  const [occurredAt, setOccurredAt] = useState(""); // local time; empty = now
  const [anonymous, setAnonymous] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState<Submitted | null>(null);

  const pickLocation = (picked: Location) => {
    setLocation(picked);
    setLocationProblem("");
  };

  const locateMe = async () => {
    setLocating(true);
    const found = await getCurrentLocation();
    setLocating(false);
    if (found) pickLocation(found);
    else setLocationProblem("We couldn't get your location. Tap the map instead.");
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return setError("Describe what happened.");
    if (!location) return setError("Tap the map to show where it happened.");

    setBusy(true);
    setError("");
    try {
      const res = await apiFetch(`${REPORTING_API}/incidents/report`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_text: text,
          lat: location.lat,
          lon: location.lon,
          anonymous,
          category: category || undefined,
          occurred_at: occurredAt ? new Date(occurredAt).toISOString() : undefined
        })
      });
      if (!res.ok) {
        setError(await refusalReason(res, "We couldn't send your report. Please try again."));
        return;
      }
      setSent(await res.json());
      setText("");
      setCategory("");
      setOccurredAt("");
      setLocation(null);
      onSent();
    } catch {
      setError("We couldn't reach the server. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  };

  if (sent) return <Confirmation report={sent} onAnother={() => setSent(null)} />;

  return (
    <form onSubmit={handleSubmit} noValidate>
      {/* The words on the left and the place on the right, or one after the other on narrow screens */}
      <div className="grid gap-x-10 gap-y-7 lg:grid-cols-2">
        <div className="flex flex-col gap-7">
          <div className="flex flex-1 flex-col">
            <label htmlFor="description" className="label">What happened?</label>
            <p id="description-hint" className="hint">
              Please don&apos;t name anyone. Phone numbers, emails, number plates and most names and addresses are hidden.
            </p>
            <textarea
              id="description"
              aria-describedby="description-hint"
              className="field min-h-36 flex-1"
              maxLength={5000}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            <VoiceInput onText={(spoken) => setText((typed) => (typed.trim() ? `${typed.trimEnd()} ${spoken}` : spoken))} />
          </div>

          <div>
            <label htmlFor="category" className="label">Type of incident</label>
            <select id="category" className="field" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">Work it out from my description</option>
              {CATEGORIES.map((value) => <option key={value} value={value}>{categoryName(value)}</option>)}
            </select>
          </div>

          <div>
            <label htmlFor="occurred-at" className="label">When was it?</label>
            <p id="occurred-at-hint" className="hint">Leave empty if it just happened.</p>
            <input
              id="occurred-at"
              type="datetime-local"
              aria-describedby="occurred-at-hint"
              className="field"
              value={occurredAt}
              onChange={(e) => setOccurredAt(e.target.value)}
            />
          </div>
        </div>

          <fieldset className="flex min-w-0 flex-col">
            <legend className="label">Where was it?</legend>
            <p className="hint">Tap the map. Other people only see the rough area.</p>
            <ReportMap selected={location} onPick={pickLocation} />
            <button type="button" onClick={locateMe} disabled={locating} className="btn btn-plain mt-2 self-start">
              {locating ? "Finding you…" : "Use my location"}
            </button>
            <p aria-live="polite" className="mt-1.5 text-muted">
              {locationProblem || (location && "Place chosen. Tap somewhere else to change it.")}
            </p>
          </fieldset>
      </div>

      {error && <p role="alert" className="notice mt-7 border-ink font-medium">{error}</p>}
      <div className="mt-7 flex flex-col gap-5 border-t border-line pt-6 md:flex-row md:items-center md:justify-between">
        <label className="flex cursor-pointer gap-3">
          <input
            type="checkbox"
            className="mt-0.5 size-6 shrink-0 accent-ink"
            checked={anonymous}
            onChange={(e) => setAnonymous(e.target.checked)}
          />
          <span>
            <span className="block font-semibold">Send anonymously</span>
            <span className="text-muted">Your account isn&apos;t saved with the report. Nobody sees your name either way.</span>
          </span>
        </label>
        <button type="submit" disabled={busy} className="btn btn-primary min-h-13 shrink-0 text-lg md:w-60">
          {busy ? "Sending…" : "Send report"}
        </button>
      </div>
    </form>
  );
}
