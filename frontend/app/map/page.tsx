"use client";
import dynamic from "next/dynamic";
import { useAuth } from "@/app/context/AuthContext";
import SiteHeader from "@/components/SiteHeader";

// Leaflet needs a browser, so the map can't be rendered on the server
const SafeMap = dynamic(() => import("@/components/SafeMap"), {
  ssr: false,
  loading: () => <p className="p-8 text-muted">Loading the map…</p>
});

export default function MapPage() {
  const { user, loading } = useAuth(); // which also sends visitors to the login page

  if (loading || !user) return <p className="p-8 text-muted">Loading…</p>;

  return (
    <div className="flex min-h-full flex-col lg:h-full">
      <SiteHeader />
      <SafeMap />
    </div>
  );
}
