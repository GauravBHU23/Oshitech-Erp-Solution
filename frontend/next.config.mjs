
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { withSentryConfig } = require("@sentry/nextjs/config");
const API = (process.env.API_URL || "http://localhost:8000").replace(/\/+$/, "");
const FAST_API = (process.env.FAST_API_URL || "http://localhost:8001").replace(/\/+$/, "");
const isProd = process.env.NODE_ENV === "production";

// Computed once per Node process and written back onto process.env itself (not just
// forwarded below) so every later read — including from a separate server/client
// compile pass during dev HMR — sees the exact same value. Reading a live "now" value
// independently in each compile pass is what caused a hydration mismatch in
// MarketingFooter's "Last updated" text when a recompile landed on the other side of
// midnight from the previous one.
if (!process.env.NEXT_PUBLIC_SITE_BUILD_DATE) {
  process.env.NEXT_PUBLIC_SITE_BUILD_DATE = new Date().toISOString();
}

const csp = [
  "default-src 'self'",
  "img-src 'self' data: blob: https:",
  "style-src 'self' 'unsafe-inline'",
  "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://www.googletagmanager.com https://checkout.razorpay.com https://sdk.cashfree.com https://mercury.phonepe.com https://challenges.cloudflare.com",
  "connect-src 'self' https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com https://api.razorpay.com https://lumberjack.razorpay.com https://*.cashfree.com https://*.phonepe.com https://*.ingest.sentry.io",
  "frame-src https://api.razorpay.com https://checkout.razorpay.com https://*.cashfree.com https://*.phonepe.com https://challenges.cloudflare.com https://www.google.com https://maps.google.com",
  "worker-src 'self'",
  "manifest-src 'self'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self' https://*.cashfree.com https://*.phonepe.com",
].join("; ");

/** @type {import('next').NextConfig} */
const nextConfig = {
  // Allow your website domain during development
  allowedDevOrigins: ["oshitech.in", "*.oshitech.in"],

  // Optional: alag build folder (jaise dev server chalte hue production build test karna)
  distDir: process.env.NEXT_DIST_DIR || ".next",

  // File tracing misses @sentry/server-runtime-injection's dynamic import; force-include it.
  outputFileTracingIncludes: {
    "/**": ["./node_modules/@sentry/server-runtime-injection/**"],
  },

  env: {
    // process.env.NEXT_PUBLIC_SITE_BUILD_DATE is set once, above, the first time
    // this module runs in this Node process — so every compile pass (server,
    // client, and any HMR recompile) forwards the identical value.
    NEXT_PUBLIC_SITE_BUILD_DATE: process.env.NEXT_PUBLIC_SITE_BUILD_DATE,
  },

  eslint: { ignoreDuringBuilds: true },

  poweredByHeader: false,

  // Django URLs me trailing slash zaroori hai, isliye Next ko slash hatane na dein
  skipTrailingSlashRedirect: true,
  async rewrites() {
    // Keep every browser API request same-origin; set API_URL for local or tunneled backends.
    const routes = [
      {
        source: "/api/:path*",
        destination: `${API}/api/:path*/`,
      },
    ];
    if (!isProd) {
      routes.push(
        { source: "/fast-api", destination: `${FAST_API}/` },
        { source: "/fast-api/:path*", destination: `${FAST_API}/:path*` },
      );
    }
    return routes;
  },

  async headers() {
    const base = [
      { key: "X-Frame-Options", value: "DENY" },
      { key: "X-Content-Type-Options", value: "nosniff" },
      // PhonePe checks the merchant origin on cross-origin checkout. Send only
      // our origin (never the registration URL or its token) to payment providers.
      { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
    ];

    if (isProd) {
      base.push({ key: "Content-Security-Policy", value: csp });
      base.push({ key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" });
    }

    return [
      { source: "/_next/static/:path*", headers: [{ key: "Cache-Control", value: "public, max-age=31536000, immutable" }] },
      { source: "/:path*", headers: base },
      {
        source: "/stre/exam/:path*",
        headers: [{ key: "Permissions-Policy", value: "camera=(self), microphone=(self), geolocation=()" }],
      },
      {
        // Camera only to scan a certificate's QR code; no microphone.
        source: "/stre/verify-certificate/:path*",
        headers: [{ key: "Permissions-Policy", value: "camera=(self), microphone=(), geolocation=()" }],
      },
    ];
  },
};

export default withSentryConfig(nextConfig, { silent: true, tunnelRoute: false });
