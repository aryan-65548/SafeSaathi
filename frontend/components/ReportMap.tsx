"use client";
import { useEffect } from "react";
import { MapContainer, Marker, TileLayer, useMap, useMapEvents, ZoomControl } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { PLACE_ICON, SURAT_CENTER, TILES } from "@/lib/map";
import type { Location } from "@/lib/sos";

function PickOnClick({ onPick }: { onPick: (location: Location) => void }) {
  useMapEvents({ click: ({ latlng }) => onPick({ lat: latlng.lat, lon: latlng.wrap().lng }) });
  return null;
}

/** Brings the chosen place into view if it was picked without the map. */
function KeepInView({ place }: { place: Location | null }) {
  const map = useMap();
  useEffect(() => {
    if (place && !map.getBounds().contains([place.lat, place.lon])) map.setView([place.lat, place.lon], 15);
  }, [map, place]);
  return null;
}

interface Props {
  selected: Location | null;
  onPick: (location: Location) => void;
}

export default function ReportMap({ selected, onPick }: Props) {
  return (
    <MapContainer
      center={SURAT_CENTER}
      zoom={12}
      zoomControl={false}
      className="isolate h-72 w-full rounded-md border border-field"
    >
      <TileLayer {...TILES} />
      <ZoomControl position="topright" />
      <PickOnClick onPick={onPick} />
      <KeepInView place={selected} />
      {selected && <Marker position={[selected.lat, selected.lon]} icon={PLACE_ICON} title="Where it happened" />}
    </MapContainer>
  );
}
