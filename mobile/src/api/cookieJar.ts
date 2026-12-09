import NitroCookies from "react-native-nitro-cookies";

/**
 * Django/fast-backend's /csrf/, /login/, /refresh/, /logout/ enforce the CSRF
 * double-submit cookie unconditionally, even for mobile (X-Client: mobile does
 * NOT exempt these 4 routes). React Native's fetch does not reliably surface
 * Set-Cookie to JS, so we parse it ourselves via NitroCookies and resend it as
 * both a Cookie header and the X-CSRFToken header on every request to those
 * routes. Everything else uses the Bearer-token path and never needs this.
 */
const CSRF_COOKIE_NAME = "csrftoken";

/** RN's fetch does not reliably expose Set-Cookie from a manual request, so the
 * initial CSRF cookie is captured by asking NitroCookies to make the GET itself
 * (it parses Set-Cookie at the native layer, not through fetch).
 *
 * getFromResponse/getFromResponseList only PARSE the response's Set-Cookie
 * headers and return them — on both iOS (URLSession, HTTPCookie.cookies(...))
 * and Android (HttpURLConnection, manual parsing) they never call through to
 * HTTPCookieStorage.setCookie / CookieManager.setCookie the way setSync does.
 * So the parsed cookie must be written to the native store explicitly, or
 * getSync/getCookieHeaderSync will keep reading an empty jar. */
export async function fetchAndStoreCsrfCookie(csrfUrl: string): Promise<void> {
  const cookies = await NitroCookies.getFromResponseList(csrfUrl);
  if (cookies.length > 0) {
    NitroCookies.setManySync(csrfUrl, cookies);
  }
}

export function captureSetCookie(baseUrl: string, setCookieHeader: string | null): void {
  if (!setCookieHeader) return;
  NitroCookies.setFromResponseSync(baseUrl, setCookieHeader);
}

export function getCsrfToken(baseUrl: string): string | null {
  const cookies = NitroCookies.getSync(baseUrl);
  return cookies[CSRF_COOKIE_NAME]?.value ?? null;
}

export function getCookieHeader(baseUrl: string): string {
  return NitroCookies.getCookieHeaderSync(baseUrl);
}
