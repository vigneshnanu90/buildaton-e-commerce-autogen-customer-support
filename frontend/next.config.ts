import type { NextConfig } from "next";

// STATIC_EXPORT=1 npm run build -> plain static site in ./out (used for the shareable preview).
const isStatic = process.env.STATIC_EXPORT === "1";

const nextConfig: NextConfig = {
  // NEXT_DIST_DIR lets the e2e suite build into its own folder (.next-e2e) without touching .next
  ...(process.env.NEXT_DIST_DIR ? { distDir: process.env.NEXT_DIST_DIR } : {}),
  ...(isStatic ? { output: "export", images: { unoptimized: true }, trailingSlash: true } : {}),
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
