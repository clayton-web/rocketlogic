import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  async redirects() {
    return [
      { source: "/fi", destination: "/recon", permanent: true },
      { source: "/fi/:path*", destination: "/recon/:path*", permanent: true },
    ];
  },
  outputFileTracingIncludes: {
    "/api/fi/files/[scenarioId]/[filename]": ["./public/recon/reports/**/*"],
  },
};

export default nextConfig;
