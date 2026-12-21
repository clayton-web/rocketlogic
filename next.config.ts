import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  outputFileTracingIncludes: {
    "/api/fi/files/[scenarioId]/[filename]": ["./public/fi/reports/**/*"],
  },
};

export default nextConfig;
