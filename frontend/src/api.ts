const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";
export const getToken = () => { try { return localStorage.getItem("token") || ""; } catch { return ""; } };
export const setToken = (t: string) => { try { t ? localStorage.setItem("token", t) : localStorage.removeItem("token"); } catch {} };

export const API_BASE = BASE || "(same site as this page)";

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  let r: Response;
  try {
    r = await fetch(BASE + path, {
      method: opts.method || "GET",
      headers: { "Content-Type": "application/json", ...(getToken() ? { Authorization: "Bearer " + getToken() } : {}) },
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
  } catch {
    throw new Error(`Cannot reach the API at ${API_BASE}. Check VITE_API_URL and CORS_ORIGINS.`);
  }
  const text = await r.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { /* not JSON */ }
  if (r.status === 401 && path.startsWith("/api/") && !path.includes("/auth/")) { setToken(""); location.hash = "#/login"; }
  if (!r.ok) throw new Error((data && data.detail) || `Request to ${API_BASE}${path} failed (${r.status})`);
  if (data === null) throw new Error(`The server at ${API_BASE} sent an empty or non-JSON reply (${r.status}). VITE_API_URL probably does not point at the API.`);
  return data as T;
}
export const usd = (c: number | null | undefined) => c == null ? "–" : (c / 100).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
