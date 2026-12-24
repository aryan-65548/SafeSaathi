import React from "react";

/** The two halves of the login and signup pages: the form, and a map of Surat's real roads. */
export default function AuthLayout({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="flex min-h-full flex-col md:flex-row">
      <main className="flex w-full flex-col px-5 py-8 sm:px-10 md:w-1/2 md:py-10 lg:px-16">
        <p className="text-xl font-bold">SafeSaathi</p>
        <div className="my-auto w-full max-w-sm py-10">
          <h1 className="mb-7 text-4xl font-bold leading-tight">{title}</h1>
          {children}
        </div>
      </main>

      <aside
        className="relative order-first h-44 bg-marigold bg-cover bg-center md:order-last md:h-auto md:w-1/2"
        style={{ backgroundImage: "url(/surat-roads.svg)" }}
      >
        <div className="absolute inset-x-0 bottom-0 bg-ink px-5 py-4 text-white sm:px-10 md:py-6">
          <p className="hidden text-2xl font-semibold leading-snug md:block">
            Directions for Surat that weigh the risk of each street, not only the distance.
          </p>
          <p className="text-sm text-white/75 md:mt-2">
            Student project. Incident data is simulated. Roads © OpenStreetMap contributors.
          </p>
        </div>
      </aside>
    </div>
  );
}
