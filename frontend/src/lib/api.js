import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
const KEY_STORE = "draft_agent_access_key";

// The backend checks X-Access-Key when DRAFT_AGENT_ACCESS_KEY is set. The key is asked for once
// and kept in this browser only; it is never built into the page.
const http = axios.create();
http.interceptors.request.use((config) => {
  const key = window.localStorage.getItem(KEY_STORE);
  if (key) config.headers["X-Access-Key"] = key;
  return config;
});
// Requests that fail together (the page loads several at once) share one prompt.
let keyPrompt = null;
const askForKey = () => {
  keyPrompt = keyPrompt || Promise.resolve().then(() => {
    const key = (window.prompt("This draft agent needs its access key (DRAFT_AGENT_ACCESS_KEY):") || "").trim();
    if (key) window.localStorage.setItem(KEY_STORE, key);
    setTimeout(() => { keyPrompt = null; }, 0);
    return key;
  });
  return keyPrompt;
};
http.interceptors.response.use(undefined, async (error) => {
  const config = error?.config;
  if (error?.response?.status === 401 && config && !config._keyRetry) {
    if (await askForKey()) return http({ ...config, _keyRetry: true });
  }
  return Promise.reject(error);
});

export const clearAccessKey = () => window.localStorage.removeItem(KEY_STORE);

export const errorText = (e) => e?.response?.data?.detail
  ? (typeof e.response.data.detail === "string" ? e.response.data.detail : JSON.stringify(e.response.data.detail))
  : e?.message || "Request failed";

export const api = {
  health: () => http.get(`${API}/health`).then((r) => r.data),
  samples: () => http.get(`${API}/samples`).then((r) => r.data.samples),
  draft: (body) => http.post(`${API}/draft`, body, { timeout: 600000 }).then((r) => r.data),
  search: (query) => http.post(`${API}/kb/search`, { query }).then((r) => r.data),
  entries: () => http.get(`${API}/kb/entries`).then((r) => r.data),
  identifiers: (text) => http.post(`${API}/identifiers`, { text }).then((r) => r.data.identifiers),
  runs: () => http.get(`${API}/runs`).then((r) => r.data.runs),
  run: (id) => http.get(`${API}/runs/${id}`).then((r) => r.data),
};

export const short = (v) => (v && v.length > 26 ? `${v.slice(0, 14)}…${v.slice(-8)}` : v);

export const STATUS = {
  draft: { label: "Draft ready for review", tone: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300" },
  needs_review: { label: "Needs agent review", tone: "border-rose-500/40 bg-rose-500/10 text-rose-300" },
  skipped: { label: "Skipped: no draft needed", tone: "border-zinc-500/40 bg-zinc-500/10 text-zinc-300" },
  error: { label: "Error", tone: "border-rose-500/40 bg-rose-500/10 text-rose-300" },
};
