import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SafeSaathi",
  description: "Risk-aware navigation for Surat",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full">
      <body className="h-full bg-gray-950 text-white">
        {children}
      </body>
    </html>
  );
}
