"use client";
import { useEffect, useRef } from "react";
import { Marker } from "maplibre-gl";
import { dot, useMap } from "@/lib/map";
import type { Location } from "@/lib/sos";

interface Props {
  selected: Location | null;
  onPick: (location: Location) => void;
}

export default function ReportMap({ selected, onPick }: Props) {
  const { container, map, failed } = useMap(12);
  const pick = useRef(onPick);
  useEffect(() => { pick.current = onPick; });

  useEffect(() => {
    map?.on("click", ({ lngLat }) => pick.current({ lat: lngLat.lat, lon: lngLat.wrap().lng }));
  }, [map]);

  useEffect(() => {
    if (!map || !selected) return;
    const at: [number, number] = [selected.lon, selected.lat];
    const marker = new Marker({ element: dot("#9be8c8", "Where it happened") }).setLngLat(at).addTo(map);
    // It may have been picked without the map
    if (!map.getBounds().contains(at)) map.flyTo({ center: at, zoom: 16 });
    return () => { marker.remove(); };
  }, [map, selected]);

  return (
    <div className="relative isolate h-72 w-full overflow-hidden lg:h-auto lg:flex-1 rounded-xl bg-surface">
      <div className="absolute inset-0"><div ref={container} className="h-full w-full" /></div>
      {failed && <p className="absolute inset-0 bg-surface p-4">The map can&apos;t be loaded. You can still use your location below.</p>}
    </div>
  );
}
