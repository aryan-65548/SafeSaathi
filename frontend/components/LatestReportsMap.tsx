"use client";
import { useEffect } from "react";
import { LngLatBounds, Marker } from "maplibre-gl";
import RiskKey from "@/components/RiskKey";
import { addRiskLayer, showRisk } from "@/components/RouteMap";
import { categoryName } from "@/lib/format";
import { dot, useMap } from "@/lib/map";
import type { Report } from "@/lib/reports";
import { currentTimeOfDay, useRiskCells } from "@/lib/routing";

// Longitude first
const CENTER = new LngLatBounds([72.8, 21.17], [72.86, 21.22]);
const CITY = new LngLatBounds([72.7, 21.05], [72.95, 21.3]);

/** The risk in Surat at this time of day, and a dot for each report. Fills its parent. */
export default function LatestReportsMap({ reports }: { reports: Report[] }) {
  const { container, map, failed } = useMap(12);
  const { cells, failed: noRisk } = useRiskCells(currentTimeOfDay());

  useEffect(() => {
    if (!map) return;
    map.cooperativeGestures.enable(); // so scrolling the page doesn't zoom the map
    addRiskLayer(map);
  }, [map]);

  useEffect(() => {
    if (map) showRisk(map, cells);
  }, [map, cells]);

  useEffect(() => {
    if (!map) return;
    const markers = reports.map(({ category, lat, lon }) =>
      new Marker({ element: dot("#9be8c8", categoryName(category)) }).setLngLat([lon, lat]).addTo(map));
    // A report from far away would shrink the city to a speck
    const view = reports.reduce((all, { lat, lon }) => (CITY.contains([lon, lat]) ? all.extend([lon, lat]) : all),
      new LngLatBounds(CENTER.getSouthWest(), CENTER.getNorthEast()));
    // Clear of the risk key and the zoom buttons
    map.fitBounds(view, { padding: { top: 76, right: 64, bottom: 44, left: 24 }, animate: false });
    return () => markers.forEach((marker) => marker.remove());
  }, [map, reports]);

  return (
    <>
      <div ref={container} className="h-full w-full" />
      {failed && <p className="absolute inset-0 bg-surface p-7 text-muted">The map can&apos;t be loaded.</p>}
      {!failed && <RiskKey failed={noRisk} />}
    </>
  );
}
