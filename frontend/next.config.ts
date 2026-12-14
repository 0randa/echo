import type { NextConfig } from "next";

const backendUrl = process.env.BACKEND_URL || "";

const nextConfig: NextConfig = {
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  ...(backendUrl
    ? {
        rewrites: async () => [
          {
            source: "/api/v1/:path*",
            destination: `${backendUrl}/api/v1/:path*`,
          },
        ],
      }
    : {}),
};

export default nextConfig;
