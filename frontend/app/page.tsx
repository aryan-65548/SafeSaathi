"use client";
import React, { useState } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useAuth } from "@/app/context/AuthContext";
import EmergencyContact from "@/components/EmergencyContact";
import Icon from "@/components/Icon";
import LatestReports from "@/components/LatestReports";
import PageLoading from "@/components/PageLoading";
import SiteHeader from "@/components/SiteHeader";
import { useSaveProfile } from "@/lib/profile";

// The map library is big, so the words come first
const CityScene = dynamic(() => import("@/components/CityScene"), { ssr: false });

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
    <p className="text-lg">
      {user?.name ? `Hello, ${user.name}. ` : "Hello. "}
      <button
        className="link decoration-ink/40"
        onClick={() => {
          setName(user?.name || "");
          setError("");
          setEditing(true);
        }}
      >
        {user?.name ? "Change name" : "Add your name"}
      </button>
    </p>
  );
}

export default function DashboardPage() {
  const { user, loading } = useAuth(); // which also sends visitors to the login page

  if (loading || !user) return <PageLoading />;

  return (
    <div className="min-h-full">
      <SiteHeader />
      <main id="main" className="mx-auto w-full min-w-0 max-w-7xl px-4 pb-28 pt-4 sm:px-8 sm:pt-8">
        <section className="relative flex items-center overflow-hidden rounded-3xl bg-mint sm:min-h-[32rem]">
          <CityScene />
          {/* Haze over the horizon, then behind the words */}
          <div className="absolute inset-x-0 top-0 h-1/3 bg-linear-to-b from-mint to-mint/0 max-sm:hidden" />
          <div className="absolute inset-0 bg-linear-to-b from-mint from-45% to-mint/0 to-65% sm:bg-linear-to-r sm:from-25% sm:to-60%" />
          <div className="relative w-full p-6 max-sm:pb-72 sm:w-1/2 sm:py-10 sm:pr-0 lg:pl-12">
            <Greeting />
            <h1 className="mt-3 text-4xl font-bold leading-[1.1] tracking-tight sm:text-5xl xl:text-6xl">Plan a safer route</h1>
            <p className="mt-4 max-w-md text-lg leading-relaxed">
              See the shortest way across Surat next to routes with less reported risk.
            </p>
            <div className="mt-7 flex max-w-xs flex-col gap-3 sm:max-lg:max-w-60">
              <Link href="/map" className="btn btn-primary min-h-14 text-lg">Open the route map</Link>
              <Link href="/report" className="btn min-h-14 bg-white text-lg hover:bg-surface">Report an incident</Link>
            </div>
          </div>
        </section>

        {/* In order of urgency on phones; on wide screens the reports are beside the rest */}
        <div className="mt-5 grid gap-5 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)] lg:grid-rows-[auto_1fr]">
          <div className="lg:col-start-2"><EmergencyContact /></div>
          <div className="lg:col-start-1 lg:row-span-2 lg:row-start-1"><LatestReports /></div>
          <section className="panel panel-dark flex flex-col lg:col-start-2">
            <h2 className="heading">Know your rights</h2>
            <div className="mt-5 flex items-center gap-4">
              <span className="avatar"><Icon name="legal" className="size-7" /></span>
              <p>
                <span className="block text-lg font-semibold leading-snug">Vidhi</span>
                <span className="text-white/80">Automated legal assistant</span>
              </p>
            </div>
            <p className="mb-5 mt-4 leading-relaxed text-white/80">
              Tell her what happened. She shows which laws may apply and how to file an FIR.
            </p>
            <Link href="/legal" className="btn btn-mint mt-auto min-h-13 w-full">Ask Vidhi</Link>
          </section>
        </div>

        <p className="mt-6 text-sm text-muted">
          Student project. Incident data is simulated. Map from OpenFreeMap, © OpenMapTiles, data © OpenStreetMap contributors.
        </p>
      </main>
    </div>
  );
}
