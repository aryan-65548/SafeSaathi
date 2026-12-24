"use client";
import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/app/context/AuthContext";

const PAGES = [
  { path: "/map", name: "Map" },
  { path: "/report", name: "Reports" },
  { path: "/legal", name: "Legal help" }
];

export default function SiteHeader() {
  const { logout } = useAuth();
  const pathname = usePathname();

  return (
    <header className="border-b border-line bg-white">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 px-5 sm:px-8">
        <Link href="/" className="py-3 text-xl font-bold">SafeSaathi</Link>
        <nav aria-label="Main" className="order-last -mx-3 flex w-full sm:order-none sm:w-auto">
          {PAGES.map((page) => {
            const current = pathname === page.path;
            return (
              <Link
                key={page.path}
                href={page.path}
                aria-current={current ? "page" : undefined}
                className={`border-b-4 px-3 pb-2 pt-3 font-medium ${
                  current ? "border-marigold" : "border-transparent hover:border-line"
                }`}
              >
                {page.name}
              </Link>
            );
          })}
        </nav>
        <button onClick={logout} className="ml-auto min-h-11 font-medium text-muted hover:text-ink">Log out</button>
      </div>
    </header>
  );
}
