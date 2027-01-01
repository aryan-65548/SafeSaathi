import type { Metadata, Viewport } from "next";
import { Hind_Vadodara } from "next/font/google";
import "./globals.css";
import { AuthProvider } from "@/app/context/AuthContext";
import SOSButton from "@/components/SOSButton";

const hind = Hind_Vadodara({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-hind",
});

export const metadata: Metadata = {
  title: { default: "SafeSaathi", template: "%s | SafeSaathi" },
  description: "Risk-aware navigation for Surat",
};

// The phone browser's own bar matches the menu
export const viewport: Viewport = { themeColor: "#ffffff" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`h-full ${hind.variable}`}>
      <body className="h-full bg-surface font-sans text-ink">
        <AuthProvider>
          {children}
          <SOSButton />
        </AuthProvider>
      </body>
    </html>
  );
}
