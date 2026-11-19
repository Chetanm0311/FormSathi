/**
 * Authenticated file download helper.
 *
 * The certificate endpoint (and the local document download endpoint) require a
 * JWT in the Authorization header. A plain <a href="…"> tag can't send headers,
 * so we fetch the file as a blob, create an object URL, click it programmatically,
 * then immediately revoke the URL.
 */

import { useAuthStore } from "../store/authStore";
import { apiUrl } from "./apiUrl";

/**
 * Fetch `url` with the current Bearer token and trigger a browser download.
 *
 * @param url       - Relative or absolute URL (e.g. /api/v1/applications/…/certificate)
 * @param filename  - The name that appears in the browser's Save dialog
 * @returns         - true on success, throws on network/auth error
 */
export async function downloadWithAuth(url: string, filename: string): Promise<void> {
  const token = useAuthStore.getState().token;

  const response = await fetch(apiUrl(url), {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });

  if (!response.ok) {
    const text = await response.text().catch(() => "");
    throw new Error(
      `Download failed (${response.status}): ${text || response.statusText}`
    );
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);

  // Programmatic click on a hidden <a> element
  const a = document.createElement("a");
  a.href = objectUrl;
  a.download = filename;
  a.style.display = "none";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);

  // Release the object URL after a short delay (Safari needs the link to stay alive briefly)
  setTimeout(() => URL.revokeObjectURL(objectUrl), 10_000);
}
