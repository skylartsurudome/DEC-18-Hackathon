import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // The engine demos moved under /demo; keep old links working.
  async redirects() {
    return ["synapse", "ordinal", "atlas", "nostalgia"].flatMap((engine) => [
      { source: `/${engine}`, destination: `/demo/${engine}`, permanent: true },
      { source: `/${engine}/:path*`, destination: `/demo/${engine}/:path*`, permanent: true },
    ]);
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
