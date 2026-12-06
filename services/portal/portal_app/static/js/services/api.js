export const store = {
  token: "",
  role: "STUDENT",
  sub: "SV001",
  page: "dashboard",
  health: { academic: false, finance: false, notification: false, integration: false },
  lastTxId: null,
};

export async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (store.token) headers["Authorization"] = "Bearer " + store.token;
  if (opts.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { ...opts, headers });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const detail = data?.detail ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : text;
    throw new Error(`${res.status} ${detail}`);
  }
  return { data, headers: res.headers };
}

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export function fmtVnd(n) {
  return new Intl.NumberFormat("vi-VN").format(Number(n || 0)) + " VND";
}

export function fmtDate(iso) {
  if (!iso) return "—";
  return iso.replace("T", " ").slice(0, 19);
}
