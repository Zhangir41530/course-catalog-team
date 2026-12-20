import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // a small self-contained server for the Docker image (DEP-03)
  output: "standalone",
  poweredByHeader: false,
  async headers() {
    // CSP needs a fresh nonce per request, so it is set in proxy.ts.
    // These do not change, so they are added to every response here.
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
};

export default nextConfig;
