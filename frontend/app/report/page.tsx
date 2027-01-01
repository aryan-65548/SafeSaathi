"use client";
import React, { useState } from "react";
import { useAuth } from "@/app/context/AuthContext";
import PageLoading from "@/components/PageLoading";
import ReportFeed from "@/components/ReportFeed";
import ReportForm from "@/components/ReportForm";
import SiteHeader from "@/components/SiteHeader";

export default function ReportPage() {
  const { user, loading } = useAuth(); // which also sends visitors to the login page
  const [sentCount, setSentCount] = useState(0);

  if (loading || !user) return <PageLoading />;

  return (
    <div className="min-h-full">
      <SiteHeader />
      <main id="main" className="mx-auto w-full min-w-0 max-w-7xl px-4 pb-28 pt-6 sm:px-8 sm:pt-10">
        <h1 className="title">Report an incident</h1>
        <p className="lead mt-2">
          Reports warn others and make the risk map better. They don&apos;t reach the police. In danger,{" "}
          <a href="tel:112" className="link">call 112</a>.
        </p>
        <p className="mt-3"><a href="#reports" className="link">Skip to what people have reported</a></p>
        <div className="mt-6 space-y-5">
          <section aria-label="Your report" className="panel">
            <ReportForm onSent={() => setSentCount((count) => count + 1)} />
          </section>
          <ReportFeed refresh={sentCount} />
        </div>
      </main>
    </div>
  );
}
