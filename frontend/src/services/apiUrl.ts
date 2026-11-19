/**
 * Where API calls go.
 *
 * Default (VITE_API_URL unset): same origin. Locally Vite proxies /api to the backend; on
 * Vercel a rewrite in vercel.json forwards it. Set VITE_API_URL to call a backend on another
 * origin directly (that backend must then allow this site's origin in CORS_ORIGINS).
 */
export const API_ORIGIN: string = (import.meta.env.VITE_API_URL ?? "").trim().replace(/\/+$/, "");

/** Turn an API path like /api/v1/applications/x/certificate into a full URL when needed. */
export function apiUrl(pathOrUrl: string): string {
  if (/^https?:\/\//i.test(pathOrUrl)) return pathOrUrl; // already absolute (e.g. a signed S3 link)
  return `${API_ORIGIN}${pathOrUrl}`;
}
