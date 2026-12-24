"use client";
import React, { useState } from "react";
import { useAuth } from "@/app/context/AuthContext";
import ReportFeed from "@/components/ReportFeed";
import ReportForm from "@/components/ReportForm";
import SiteHeader from "@/components/SiteHeader";

export default function ReportPage() {
  const { user, loading } = useAuth(); // which also sends visitors to the login page
  const [sentCount, setSentCount] = useState(0);

  if (loading || !user) return <p className="p-8 text-muted">Loading…</p>;

  return (
    <div className="min-h-full pb-28">
      <SiteHeader />
      <main className="mx-auto grid max-w-6xl gap-x-16 gap-y-14 px-5 py-8 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <section>
          <h1 className="text-3xl font-bold leading-tight">Report an incident</h1>
          <p className="mb-6 mt-2">
            Reports warn others and make the risk map better. They don&apos;t reach the police. In danger,{" "}
            <a href="tel:112" className="link">call 112</a>.
          </p>
          <p className="mb-6 lg:hidden"><a href="#reports" className="link">Skip to what people have reported</a></p>
          <ReportForm onSent={() => setSentCount((count) => count + 1)} />
        </section>
        <ReportFeed refresh={sentCount} />
      </main>
    </div>
  );
}
