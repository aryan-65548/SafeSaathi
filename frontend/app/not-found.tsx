import type { Metadata } from "next";
import Link from "next/link";
import Logo from "@/components/Logo";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <main className="grid min-h-full place-content-center justify-items-center gap-4 p-8 text-center">
      <Logo />
      <h1 className="title mt-4">This page doesn&apos;t exist</h1>
      <p className="text-lg text-muted">The link may be old or mistyped.</p>
      <Link href="/" className="btn btn-primary mt-2">Go to the home page</Link>
    </main>
  );
}
