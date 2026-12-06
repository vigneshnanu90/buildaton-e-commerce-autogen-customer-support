import type { NextConfig } from "next";

// STATIC_EXPORT=1 npm run build -> plain static site in ./out (used for the shareable preview).
const isStatic = process.env.STATIC_EXPORT === "1";

const nextConfig: NextConfig = {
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
