const BASE = import.meta.env.VITE_API_BASE || "/api";

export function getToken() {
  return localStorage.getItem("token") || "";
}
export function setToken(t) {
  if (t) localStorage.setItem("token", t);
  else localStorage.removeItem("token");
}

async function handle(res) {
  if (res.status === 401) {
    setToken("");
    if (!location.pathname.startsWith("/login")) location.href = "/login";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const j = await res.json();
      msg = j.detail || JSON.stringify(j);
    } catch (e) {}
    throw new Error(msg);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("application/json") ? res.json() : res.text();
}

function authHeaders(extra = {}) {
  const t = getToken();
  return t ? { Authorization: `Bearer ${t}`, ...extra } : extra;
}

export const api = {
  async login(email, password) {
    const body = new URLSearchParams({ username: email, password });
    const res = await fetch(`${BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    });
    return handle(res);
  },
  get: (p) => fetch(`${BASE}${p}`, { headers: authHeaders() }).then(handle),
  post: (p, body) =>
    fetch(`${BASE}${p}`, {
      method: "POST",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(body ?? {}),
    }).then(handle),
  patch: (p, body) =>
    fetch(`${BASE}${p}`, {
      method: "PATCH",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(body ?? {}),
    }).then(handle),
  del: (p) => fetch(`${BASE}${p}`, { method: "DELETE", headers: authHeaders() }).then(handle),
  upload: (p, file, fields = {}) => {
    const fd = new FormData();
    fd.append("file", file);
    Object.entries(fields).forEach(([k, v]) => fd.append(k, v));
    return fetch(`${BASE}${p}`, { method: "POST", headers: authHeaders(), body: fd }).then(handle);
  },
  // download a protected file (needs the login token, so a plain <a href> won't do)
  async download(p, filename) {
    const res = await fetch(`${BASE}${p}`, { headers: authHeaders() });
    if (!res.ok) return handle(res);
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = filename || "file";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  },
};
