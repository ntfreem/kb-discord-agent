import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Loader2, Search, ShieldCheck, ShieldX } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, errorText, short } from "@/lib/api";

const num = (v, d = 3) => (v == null ? "—" : Number(v).toFixed(d));

const IdChecker = () => {
  const [text, setText] = useState("");
  const [ids, setIds] = useState(null);
  const check = () => api.identifiers(text).then(setIds).catch((e) => toast.error(errorText(e)));
  return (
    <section className="panel p-4" data-testid="identifier-checker">
      <div className="eyebrow mb-2">Identifier checker</div>
      <div className="flex gap-2">
        <Input value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && check()} placeholder="Paste text with addr1… / stake1… / 64-hex hashes"
          className="font-mono text-xs" data-testid="identifier-input" />
        <Button onClick={check} variant="secondary" data-testid="identifier-check-button">Check</Button>
      </div>
      {ids && (
        <ul className="mt-3 space-y-1.5" data-testid="identifier-results">
          {ids.length ? ids.map((x) => (
            <li key={x.value} className="flex items-start gap-2 text-[12.5px]">
              {x.valid ? <ShieldCheck className="mt-0.5 h-3.5 w-3.5 text-emerald-400" /> : <ShieldX className="mt-0.5 h-3.5 w-3.5 text-rose-400" />}
              <span><span className="font-mono text-muted-foreground">{x.type}</span> <span className="font-mono">{short(x.value)}</span> · {x.detail}</span>
            </li>
          )) : <li className="text-xs text-muted-foreground">No identifiers found</li>}
        </ul>
      )}
    </section>
  );
};

export default function KbExplorer({ health }) {
  const [q, setQ] = useState("");
  const [res, setRes] = useState(null);
  const [loading, setLoading] = useState(false);
  const [entries, setEntries] = useState([]);
  useEffect(() => { api.entries().then((d) => setEntries(d.entries)).catch(() => {}); }, []);

  const search = async () => {
    if (!q.trim()) return;
    setLoading(true);
    try { setRes(await api.search(q)); } catch (e) { toast.error(errorText(e)); } finally { setLoading(false); }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
      <div className="flex flex-col gap-4">
        <section className="panel p-4" data-testid="kb-search-panel">
          <div className="eyebrow mb-1">Hybrid search · BM25 + vector · RRF</div>
          <p className="mb-3 text-[11px] text-muted-foreground">{health?.kb?.detail}</p>
          <div className="flex gap-2">
            <Input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && search()} placeholder="e.g. NIGHT claim not showing in wallet" data-testid="kb-search-input" />
            <Button onClick={search} disabled={loading} className="bg-blue-600 hover:bg-blue-700" data-testid="kb-search-button">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            </Button>
          </div>
          {res && (
            <ul className="mt-4 space-y-2" data-testid="kb-search-results">
              {res.results.length ? res.results.map((r) => (
                <li key={r.source_id} className="rounded-md border border-[#202534] bg-[#12151c] p-3">
                  <div className="text-sm font-medium">{r.title}</div>
                  <div className="font-mono text-[10.5px] text-muted-foreground">bm25 {num(r.bm25)} · sim {num(r.similarity)} · rrf {num(r.rrf, 4)} · score {num(r.score, 4)} · p{r.priority}</div>
                  <p className="mt-1 line-clamp-3 text-[12.5px] text-foreground/80">{r.content}</p>
                </li>
              )) : <li className="text-xs text-muted-foreground">No results</li>}
            </ul>
          )}
        </section>
        <IdChecker />
      </div>
      <section className="panel p-4" data-testid="kb-entries-panel">
        <div className="eyebrow mb-3">Entries · {entries.length} {health?.kb?.mode === "mock" ? "(MOCK)" : ""}</div>
        <ul className="max-h-[75vh] space-y-2 overflow-auto scroll-thin">
          {entries.map((e) => (
            <li key={e.id} className="rounded-md border border-[#202534] bg-[#12151c] p-3" data-testid={`kb-entry-${e.id}`}>
              <div className="flex items-center gap-2 text-[13px]"><span className="rounded bg-[#1e222e] px-1.5 py-px font-mono text-[10px] text-muted-foreground">{e.type}</span>{e.title}</div>
            </li>
          ))}
          {!entries.length && <li className="text-xs text-muted-foreground">Entry list is shown for the mock KB only.</li>}
        </ul>
      </section>
    </div>
  );
}
