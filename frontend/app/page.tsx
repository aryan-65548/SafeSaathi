"use client";
import React, { useState } from "react";
import Link from "next/link";
import { useAuth } from "@/app/context/AuthContext";
import EmergencyContact from "@/components/EmergencyContact";
import LatestReports from "@/components/LatestReports";
import SiteHeader from "@/components/SiteHeader";
import { useSaveProfile } from "@/lib/profile";

function Greeting() {
  const { user } = useAuth();
  const { save, saving, error, setError } = useSaveProfile();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (await save({ name: name.trim() })) setEditing(false);
  };

  if (editing) {
    return (
      <form onSubmit={handleSubmit}>
        <label htmlFor="name" className="label">Your name</label>
        <div className="flex max-w-md flex-wrap gap-3">
          <input
            id="name"
            required
            pattern=".*\S.*"
            title="Your name"
            autoComplete="name"
            className="field w-auto min-w-0 flex-1 basis-48"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <button type="submit" disabled={saving} className="btn btn-primary">{saving ? "Saving…" : "Save"}</button>
          <button type="button" onClick={() => setEditing(false)} className="btn btn-plain">Cancel</button>
        </div>
        {error && <p role="alert" className="mt-2 font-medium">{error}</p>}
      </form>
    );
  }

  return (
    <div className="flex flex-wrap items-baseline gap-x-4">
      <h1 className="text-3xl font-bold leading-tight">{user?.name ? `Hello, ${user.name}` : "Hello"}</h1>
      <button
        className="link"
        onClick={() => {
          setName(user?.name || "");
          setError("");
          setEditing(true);
        }}
      >
        {user?.name ? "Change name" : "Add your name"}
      </button>
    </div>
  );
}

export default function DashboardPage() {
  const { user, loading } = useAuth(); // which also sends visitors to the login page

  if (loading || !user) return <p className="p-8 text-muted">Loading…</p>;

  return (
    <div className="min-h-full pb-28">
      <SiteHeader />
      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8">
        <Greeting />

        <div className="mt-6 grid gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <Link
            href="/map"
            className="group flex min-h-80 flex-col justify-end overflow-hidden rounded-md bg-marigold bg-cover bg-bottom sm:bg-[center_44%] lg:min-h-96"
            style={{ backgroundImage: "url(/surat-roads.svg)" }}
          >
            <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4 bg-ink p-6 text-white">
              <div className="max-w-md">
                <h2 className="text-3xl font-bold leading-tight">Plan a safer route</h2>
                <p className="mt-1 text-white/80">Compare the shortest way with ones that avoid riskier streets.</p>
              </div>
              <span className="btn bg-marigold text-ink group-hover:bg-white">Open the map</span>
            </div>
          </Link>

          <EmergencyContact />
        </div>

        <div className="mt-12 grid gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <LatestReports />
          <section>
            <h2 className="text-2xl font-bold">Know your rights</h2>
            <p className="mt-3">
              Describe what happened and see which laws may apply, what the punishment is and how to file an FIR.
            </p>
            <Link href="/legal" className="btn btn-plain mt-4 w-full">Get legal help</Link>
          </section>
        </div>
      </main>
    </div>
  );
}
