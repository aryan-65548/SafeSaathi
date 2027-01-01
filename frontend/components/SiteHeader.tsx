"use client";
import React, { ViewTransition } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/app/context/AuthContext";
import Icon, { type IconName } from "@/components/Icon";
import Logo from "@/components/Logo";

const PAGES: { path: string; name: string; icon: IconName }[] = [
  { path: "/", name: "Home", icon: "home" },
  { path: "/map", name: "Map", icon: "route" },
  { path: "/report", name: "Reports", icon: "report" },
  { path: "/legal", name: "Legal help", icon: "legal" }
];

/** The menu: a bar that stays at the top. On phones the pages are in a second bar at the bottom, with the SOS button. */
export default function SiteHeader() {
  const { logout } = useAuth();
  const pathname = usePathname();

  return (
    <header className="z-30 shrink-0 border-line bg-white md:sticky md:top-0 md:border-b">
      <a href="#main" className="btn btn-primary sr-only focus:not-sr-only focus:fixed focus:px-5 focus:py-2 focus:left-3 focus:top-3 focus:z-50">
        Skip to main content
      </a>
      <div className="flex h-16 items-center gap-5 whitespace-nowrap px-5 lg:gap-10 sm:px-8">
        <Link href="/" className="rounded-lg">
          <Logo />
        </Link>
        <nav
          aria-label="Main"
          className="tab-bar flex gap-1 max-md:fixed max-md:inset-x-0 max-md:bottom-0 max-md:z-30 max-md:grid max-md:h-16 max-md:grid-cols-5 max-md:gap-0 max-md:bg-white max-md:shadow-float"
        >
          {PAGES.map(({ path, name, icon }) => {
            const current = pathname === path;
            return (
              <Link
                key={path}
                href={path}
                aria-current={current ? "page" : undefined}
                className={`relative isolate flex items-center justify-center font-medium transition-colors max-md:flex-col max-md:gap-0.5 max-md:text-sm md:min-h-11 md:gap-2 md:rounded-xl md:px-3 lg:px-4 ${
                  current ? "font-semibold text-ink" : "text-muted hover:text-ink md:hover:bg-surface"
                }`}
              >
                {/* Glides to the page you go to. On phones it is only behind the icon. */}
                {current && (
                  <ViewTransition name="menu-mark">
                    <span aria-hidden className="absolute -z-10 bg-mint max-md:inset-x-[calc(50%-1.625rem)] max-md:top-2 max-md:h-7 max-md:rounded-full md:inset-0 md:rounded-xl" />
                  </ViewTransition>
                )}
                <span className="max-md:py-0.5"><Icon name={icon} /></span>
                {name}
              </Link>
            );
          })}
        </nav>
        <button onClick={logout} className="ml-auto min-h-11 rounded-xl font-medium text-muted hover:text-ink">
          Log out
        </button>
      </div>
    </header>
  );
}
