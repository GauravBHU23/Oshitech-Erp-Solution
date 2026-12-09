import Constants from "expo-constants";

/** The CSRF cookie fast-backend sets on /csrf|login|refresh|logout carries the
 * Secure attribute (AUTH_COOKIE_SECURE=True in start-local.ps1), which native
 * cookie stores (and browsers) refuse to store or send over plain HTTP. So the
 * dev default must go through Traefik's trusted-CA HTTPS front door, not hit
 * uvicorn's loopback HTTP port directly. Traefik's local-infra/traefik/routes.yml
 * sends bare /api/* to Django — FastAPI only answers under /fast-api/*, with
 * that prefix stripped before it reaches uvicorn.
 *
 * Override via EXPO_PUBLIC_API_BASE_URL for an Android emulator
 * (https://10.0.2.2:8443/fast-api) or a physical device (your machine's LAN IP
 * over HTTPS), since "localhost" from the device means the device itself. */
export const API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "https://localhost:8443/fast-api";

export const TURNSTILE_SITE_KEY = process.env.EXPO_PUBLIC_TURNSTILE_SITE_KEY || "";

export const APP_VERSION = Constants.expoConfig?.version ?? "1.0.0";
