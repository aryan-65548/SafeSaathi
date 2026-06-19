"use client";
import dynamic from "next/dynamic";

const SafeMap = dynamic(() => import("./SafeMap"), { ssr: false });

export default function MapWrapper() {
  return <SafeMap />;
}