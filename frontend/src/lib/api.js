import axios from "axios";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export const errorText = (e) => e?.response?.data?.detail
  ? (typeof e.response.data.detail === "string" ? e.response.data.detail : JSON.stringify(e.response.data.detail))
  : e?.message || "Request failed";

export const api = {
  health: () => axios.get(`${API}/health`).then((r) => r.data),
  samples: () => axios.get(`${API}/samples`).then((r) => r.data.samples),
  draft: (body) => axios.post(`${API}/draft`, body, { timeout: 600000 }).then((r) => r.data),
  search: (query) => axios.post(`${API}/kb/search`, { query }).then((r) => r.data),
  entries: () => axios.get(`${API}/kb/entries`).then((r) => r.data),
  identifiers: (text) => axios.post(`${API}/identifiers`, { text }).then((r) => r.data.identifiers),
  runs: () => axios.get(`${API}/runs`).then((r) => r.data.runs),
  run: (id) => axios.get(`${API}/runs/${id}`).then((r) => r.data),
};

export const short = (v) => (v && v.length > 26 ? `${v.slice(0, 14)}…${v.slice(-8)}` : v);

export const STATUS = {
  draft: { label: "Draft ready for review", tone: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300" },
  needs_review: { label: "Needs agent review", tone: "border-rose-500/40 bg-rose-500/10 text-rose-300" },
  skipped: { label: "Skipped: no draft needed", tone: "border-zinc-500/40 bg-zinc-500/10 text-zinc-300" },
  error: { label: "Error", tone: "border-rose-500/40 bg-rose-500/10 text-rose-300" },
};
