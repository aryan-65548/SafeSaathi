"use client";
import { useState } from "react";
import dynamic from "next/dynamic";
import { useAuth } from "@/app/context/AuthContext";
import PageLoading from "@/components/PageLoading";
import SiteHeader from "@/components/SiteHeader";

// MapLibre needs a browser, so the map can't be rendered on the server
const SafeMap = dynamic(() => import("@/components/SafeMap"), {
  ssr: false,
  loading: () => <p className="p-8 text-muted">Loading the map…</p>
});

export default function MapPage() {
  const { user, loading } = useAuth(); // which also sends visitors to the login page
  const [navigating, setNavigating] = useState(false); // fills the screen with the map

  if (loading || !user) return <PageLoading />;

  return (
    <div className={`flex flex-col ${navigating ? "h-dvh" : "min-h-full lg:h-full"}`}>
      {!navigating && <SiteHeader />}
      <SafeMap navigating={navigating} onNavigate={setNavigating} />
    </div>
  );
}
