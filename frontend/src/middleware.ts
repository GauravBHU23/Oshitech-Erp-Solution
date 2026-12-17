import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

/**
 * The production Next server proxies browser API calls to the loopback
 * Waitress origin. Tell Django that the original request came through the
 * HTTPS ingress, otherwise SECURE_SSL_REDIRECT turns the internal proxy call
 * into a redirect and public widgets receive no data.
 */
export function middleware(request: NextRequest) {
  const path = request.nextUrl.pathname;
  const maintenance = process.env.MAINTENANCE_MODE === "true";
  const maintenanceAllowed = path === "/maintenance" || path === "/support" || path.startsWith("/api/v1/auth/me/") || path.startsWith("/_next/") || path === "/logo.svg";
  if (maintenance && !maintenanceAllowed && !path.startsWith("/api/")) {
    return NextResponse.redirect(new URL("/maintenance", request.url));
  }
  if (!path.startsWith("/api/")) return NextResponse.next();

  const headers = new Headers(request.headers);
  headers.set("x-forwarded-proto", "https");
  headers.set("x-forwarded-host", "api.oshitech.in");
  headers.set("host", "api.oshitech.in");
  // Keep the original visitor identity when Next proxies to loopback. Without
  // this, Django sees one proxy IP for every visitor and shared throttles
  // produce false 429 responses across the whole site.
  const clientIp = request.headers.get("cf-connecting-ip");
  if (clientIp) {
    headers.set("cf-connecting-ip", clientIp);
    headers.set("x-forwarded-for", clientIp);
  }
  return NextResponse.next({ request: { headers } });
}

export const config = {
  matcher: ["/api/:path*"],
};
