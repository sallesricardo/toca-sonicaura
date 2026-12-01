import type { NextConfig } from "next";

// O navegador só fala com este servidor: /api/* é repassado ao backend (mesma origem = sem CORS e o
// cookie de sessão vale também para <audio>/<img>). O destino é lido na hora do build.
const BACKEND_URL = (process.env.BACKEND_URL ?? "http://localhost:8000").replace(/\/$/, "");

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` }];
  },
  experimental: { proxyTimeout: 5 * 60 * 1000 }, // scans e exportações longos não caem em 30 s
  cacheComponents: true,
  partialPrefetching: true,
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
