import React from "react";
import dynamic from "next/dynamic";
import Logo from "@/components/Logo";

// The map library is big, so the form comes first
const CityScene = dynamic(() => import("@/components/CityScene"), { ssr: false });

/** The two halves of the login and signup pages: the form, and a trip through Surat. */
export default function AuthLayout({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="flex min-h-full flex-col bg-white md:flex-row">
      <main className="flex w-full flex-col px-5 py-8 sm:px-10 md:w-1/2 md:py-10 lg:px-16">
        <Logo />
        <div className="my-auto w-full max-w-sm py-8 md:py-10">
          <h1 className="title mb-7">{title}</h1>
          {children}
        </div>
      </main>

      <aside className="order-first flex flex-col md:order-last md:sticky md:top-0 md:h-dvh md:w-1/2">
        <div className="relative h-44 overflow-hidden bg-mint md:h-auto md:min-h-0 md:flex-1">
          <CityScene centered />
          <div className="absolute inset-x-0 top-0 h-1/3 bg-linear-to-b from-mint to-mint/0" />
        </div>
        <div className="bg-ink px-5 py-3 text-white sm:px-10 md:py-6">
          <p className="font-semibold leading-snug md:text-2xl">
            Directions for Surat that weigh the risk of each street, not only the distance.
          </p>
          <p className="mt-1 text-sm text-white/75 md:mt-2">
            Student project. Incident data is simulated. Map from OpenFreeMap, © OpenMapTiles, data © OpenStreetMap contributors.
          </p>
        </div>
      </aside>
    </div>
  );
}
