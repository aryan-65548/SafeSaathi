import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  devIndicators: false, // it would cover the SOS button
  experimental: { viewTransition: true }, // the mark in the menu glides, see the end of globals.css
};

export default nextConfig;
