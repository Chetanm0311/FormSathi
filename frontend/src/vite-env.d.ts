/// <reference types="vite/client" />

interface ImportMetaEnv {
  /**
   * Where the backend lives, e.g. https://formsathi-api.onrender.com (no trailing path).
   * Leave unset to call the same origin: Vite's dev proxy locally, or a Vercel rewrite in
   * production (see frontend/vercel.json).
   */
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
