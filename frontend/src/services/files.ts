import api from "./api";

/**
 * Fetch a file that sits behind authentication and show or save it.
 *
 * A plain <a href> can't be used for these files: the browser would not send the Bearer
 * token, so the API would answer 403. Instead the file is fetched with the authenticated
 * client and handed to the browser as a temporary object URL.
 *
 *   mode "view"     opens it in a new tab (PDF / image viewers)
 *   mode "download" saves it under `filename`
 */
export async function openProtectedFile(
  url: string,
  mode: "view" | "download",
  filename?: string
): Promise<void> {
  // Open the tab immediately, inside the click, so pop-up blockers allow it. We point it at
  // the file once the download has finished.
  const tab = mode === "view" ? window.open("", "_blank") : null;
  try {
    // The API hands out paths like /api/v1/documents/download/x; our client already adds the
    // /api/v1 prefix. Absolute URLs (e.g. a signed S3 link) are used as they are.
    if (/^https?:\/\//i.test(url)) {
      if (tab) tab.location.href = url;
      else window.open(url, "_blank");
      return;
    }
    const path = url.replace(/^\/api\/v1/, "");
    const res = await api.get<Blob>(path, { responseType: "blob" });
    const objectUrl = URL.createObjectURL(res.data);

    if (tab) {
      tab.location.href = objectUrl;
    } else {
      const a = document.createElement("a");
      a.href = objectUrl;
      a.download = filename ?? "file";
      document.body.appendChild(a);
      a.click();
      a.remove();
    }
    // Free the memory once the browser has had time to load it.
    setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
  } catch (err) {
    tab?.close();
    throw err;
  }
}
