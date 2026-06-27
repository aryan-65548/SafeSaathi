"use client";
import { useEffect } from "react";
import { MapContainer, TileLayer, Marker, useMapEvents } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

const SURAT_CENTER: [number, number] = [21.1702, 72.8311];

function MapClickHandler({ onLocationSelect }: { onLocationSelect: (lat: number, lon: number) => void }) {
  useMapEvents({
    click(e) {
      onLocationSelect(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

export default function ReportMap({
  selectedLocation,
  onLocationSelect
}: {
  selectedLocation: { lat: number; lon: number } | null;
  onLocationSelect: (lat: number, lon: number) => void;
}) {
  const markerIcon = L.divIcon({
    className: "",
    html: `<div style="background:#ef4444;width:16px;height:16px;border-radius:50%;border:3px solid white;box-shadow:0 0 12px rgba(239,68,68,0.7)"></div>`
  });

  return (
    <div className="w-full h-[220px] rounded-xl overflow-hidden border border-slate-800/80 relative bg-slate-950">
      <MapContainer
        center={selectedLocation ? [selectedLocation.lat, selectedLocation.lon] : SURAT_CENTER}
        zoom={12}
        className="w-full h-full"
        zoomControl={false}
      >
        <TileLayer
          className="google-dark-tiles"
          url="https://mt1.google.com/vt/lyrs=m&x={x}&y={y}&z={z}"
          attribution='&copy; Google Maps'
        />
        <MapClickHandler onLocationSelect={onLocationSelect} />
        {selectedLocation && (
          <Marker position={[selectedLocation.lat, selectedLocation.lon]} icon={markerIcon} />
        )}
      </MapContainer>
      <div className="absolute bottom-2 right-2 bg-slate-900/90 backdrop-blur-md px-2 py-1 rounded text-[9px] font-bold text-slate-400 border border-slate-800 pointer-events-none z-[1000]">
        Click map to select coordinates
      </div>
    </div>
  );
}
