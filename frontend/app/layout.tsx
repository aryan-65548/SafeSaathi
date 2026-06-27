import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/app/context/AuthContext";
import SOSButton from "@/components/SOSButton";

export const metadata: Metadata = {
  title: "SafeSaathi",
  description: "Risk-aware navigation for Surat",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full">
      <body className="h-full bg-gray-950 text-white">
        <AuthProvider>
          {children}
          <SOSButton />
        </AuthProvider>
      </body>
    </html>
  );
}
