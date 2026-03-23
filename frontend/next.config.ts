import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // API calls proxied to backend in development
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: "http://localhost:8000/api/:path*",
      },
    ];
  },
};

export default nextConfig;
