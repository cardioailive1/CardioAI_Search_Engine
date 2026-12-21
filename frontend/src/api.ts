// Requests go to this site's own /api. Render forwards /api/* to the API service (see render.yaml), so no CORS and no API address is baked into the build.
const BASE = "";
export const getToken = () => { try { return localStorage.getItem("token") || ""; } catch { return ""; } };
export const setToken = (t: string) => { try { t ? localStorage.setItem("token", t) : localStorage.removeItem("token"); } catch {} };

export const API_BASE = location.origin;

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  let r: Response;
  try {
    r = await fetch(BASE + path, {
      method: opts.method || "GET",
      headers: { "Content-Type": "application/json", ...(getToken() ? { Authorization: "Bearer " + getToken() } : {}) },
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
  } catch {
    throw new Error(`Cannot reach the API at ${API_BASE}. Check that the API service is live.`);
  }
  const text = await r.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { /* not JSON */ }
  if (r.status === 401 && path.startsWith("/api/") && !path.includes("/auth/")) { setToken(""); location.hash = "#/login"; }
  if (!r.ok) throw new Error((data && data.detail) || `Request to ${API_BASE}${path} failed (${r.status})`);
  if (data === null) throw new Error(`The server at ${API_BASE} sent an empty or non-JSON reply (${r.status}). the /api forwarding rule on the UI service is probably missing.`);
  return data as T;
}
export const usd = (c: number | null | undefined) => c == null ? "–" : (c / 100).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
