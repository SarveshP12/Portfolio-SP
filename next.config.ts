import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Browser tests build into a separate directory so they never overwrite the regular build.
  distDir: process.env.NEXT_DIST_DIR || ".next",
};

export default nextConfig;
