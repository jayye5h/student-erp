import axios from "axios";
import useSWR from "swr";
import { useMemo } from "react";

const BASE = (process.env.REACT_APP_BACKEND_URL || "").replace(/\/+$/, "");
export const API = `${BASE}/api`;
export const api = axios.create({ baseURL: API, withCredentials: true });

const ACCESS_KEY = "biglyp_access_token";
const REFRESH_KEY = "biglyp_refresh_token";

export function setTokens(data) {
  if (data?.access_token) localStorage.setItem(ACCESS_KEY, data.access_token);
  if (data?.refresh_token) localStorage.setItem(REFRESH_KEY, data.refresh_token);
}

export function clearTokens() {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export const assetUrl = (p) => {
  if (!p) return "";
  if (p.startsWith("http") || p.startsWith("data:")) return p;
  return `${BASE}${p.startsWith("/") ? "" : "/"}${p}`;
};

api.interceptors.request.use((cfg) => {
  const tok = localStorage.getItem(ACCESS_KEY);
  if (tok && !cfg.headers?.Authorization) {
    cfg.headers = cfg.headers || {};
    cfg.headers.Authorization = `Bearer ${tok}`;
  }
  return cfg;
});

let refreshing = null;
api.interceptors.response.use(
  (r) => r,
  async (err) => {
    const cfg = err.config || {};
    const url = cfg.url || "";
    if (err.response?.status === 401 && !cfg._retry && !url.includes("/auth/refresh") && !url.includes("/auth/login")) {
      cfg._retry = true;
      try {
        const rt = localStorage.getItem(REFRESH_KEY);
        refreshing = refreshing || api.post("/auth/refresh", rt ? { refresh_token: rt } : {});
        const res = await refreshing;
        if (res?.data?.access_token) setTokens(res.data);
        refreshing = null;
        if (cfg.headers) delete cfg.headers.Authorization;
        return api(cfg);
      } catch (e) {
        refreshing = null;
        clearTokens();
      }
    }
    return Promise.reject(err);
  }
);

export const fetcher = (url) => api.get(url).then((r) => r.data);

export function errMsg(e) {
  const d = e?.response?.data?.detail;
  if (d == null) return e?.message || "Something went wrong. Please try again.";
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((x) => (x && typeof x.msg === "string" ? x.msg : JSON.stringify(x))).join(" ");
  if (typeof d.msg === "string") return d.msg;
  return String(d);
}

export const useApi = (path, opts) => useSWR(path, fetcher, { revalidateOnFocus: false, ...opts });

export function selectYear(tenantId, yearId) {
  localStorage.setItem(`ay_${tenantId}`, yearId);
  window.location.reload();
}

export function useConfig() {
  const { data, mutate, isLoading } = useApi("/config/all");
  const maps = useMemo(() => {
    if (!data) return { gradeName: () => "", sectionLabel: () => "", subjectName: () => "", teacherName: () => "" };
    const g = Object.fromEntries(data.grades.map((x) => [x.id, x]));
    const s = Object.fromEntries(data.sections.map((x) => [x.id, x]));
    const sub = Object.fromEntries(data.subjects.map((x) => [x.id, x]));
    const t = Object.fromEntries(data.teachers.map((x) => [x.user_id, x]));
    const picked = localStorage.getItem(`ay_${data.tenant?.id}`);
    const currentYear = data.academic_years.find((y) => y.id === picked) || data.academic_years.find((y) => y.is_current);
    return {
      gradeName: (id) => g[id]?.name || "",
      sectionLabel: (id) => (s[id] ? `${g[s[id].grade_id]?.name || ""}-${s[id].name}` : ""),
      subjectName: (id) => sub[id]?.name || "",
      teacherName: (id) => t[id]?.name || "",
      currentYear,
      sortedSections: [...data.sections].sort((a, b) => (g[a.grade_id]?.order || 0) - (g[b.grade_id]?.order || 0) || a.name.localeCompare(b.name)),
    };
  }, [data]);
  return { cfg: data, mutate, isLoading, ...maps };
}

export async function streamAI(question, onChunk) {
  const tok = localStorage.getItem(ACCESS_KEY);
  const headers = { "Content-Type": "application/json" };
  if (tok) headers.Authorization = `Bearer ${tok}`;
  const res = await fetch(`${API}/ai/query`, {
    method: "POST",
    credentials: "include",
    headers,
    body: JSON.stringify({ question }),
  });
  if (!res.ok) throw new Error(res.status === 403 ? "You do not have access to AI insights" : "AI request failed");
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    const parts = buf.split("\n\n");
    buf = parts.pop();
    for (const p of parts) {
      const line = p.replace(/^data: /, "");
      if (line === "[DONE]") return;
      try {
        const j = JSON.parse(line);
        if (j.error) throw new Error(j.error);
        if (j.t) onChunk(j.t);
      } catch (e) {
        if (e.message && !e.message.includes("JSON")) throw e;
      }
    }
  }
}
