import { NGROK_SKIP_BROWSER_WARNING_HEADERS } from "@/lib/api";

/** Downloads a candidate PDF that the server returns for a registration token. */
export async function downloadStrePdf(urlPath: string, token: string, filename: string, failMessage: string) {
  const response = await fetch(urlPath, {
    method: "POST",
    cache: "no-store",
    credentials: "same-origin",
    headers: { ...NGROK_SKIP_BROWSER_WARNING_HEADERS, "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = body && typeof body === "object" && "detail" in body && typeof body.detail === "string"
      ? body.detail
      : failMessage;
    throw new Error(detail);
  }
  const file = await response.blob();
  if (!file.size) throw new Error(`${failMessage} (empty file).`);
  const objectUrl = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}
