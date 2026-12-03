import { BookOpen, Radio, Ban } from "lucide-react";
import { short } from "@/lib/api";

const num = (v, d = 3) => (v == null ? "—" : Number(v).toFixed(d));

const KbEntry = ({ k }) => (
  <li className="rounded-md border border-blue-500/20 bg-[#12151c] p-2.5" data-testid={`kb-source-${k.ref}`}>
    <div className="flex items-start gap-2 text-[13px]">
      <span className="font-mono text-[11px] font-bold text-blue-300">{k.ref}</span>
      <span className="min-w-0 flex-1">
        <span className="text-foreground/90">{k.title}</span>
        <span className="ml-1.5 rounded bg-[#1e222e] px-1.5 py-px font-mono text-[10px] text-muted-foreground">{k.kind}</span>
        {k.url && <a href={k.url} target="_blank" rel="noreferrer" className="block truncate font-mono text-[10.5px] text-cyan-400/80 hover:underline">{k.url}</a>}
      </span>
    </div>
    <div className="mt-1 font-mono text-[10.5px] text-muted-foreground">bm25 {num(k.bm25)} · sim {num(k.similarity)} · rrf {num(k.rrf, 4)} · score {num(k.score, 4)}</div>
  </li>
);

const LiveEntry = ({ l }) => (
  <li className="rounded-md border border-violet-500/20 bg-[#12151c] p-2.5" data-testid={`live-source-${l.ref}`}>
    <div className="flex flex-wrap items-center gap-2 text-[12px]">
      <span className="font-mono text-[11px] font-bold text-violet-300">{l.ref}</span>
      <span className="rounded bg-[#1e222e] px-1.5 py-px font-mono text-[10px] text-muted-foreground">{l.intent}</span>
      <span className="font-mono text-foreground/80" title={l.value}>{short(l.value)}</span>
      {l.mode === "mock" && <span className="rounded border border-amber-500/40 px-1 text-[9.5px] font-bold uppercase text-amber-300">mock</span>}
      <span className="ml-auto font-mono text-[10.5px] text-muted-foreground">{l.ms} ms</span>
    </div>
    <p className={`mt-1 text-[13px] ${l.ok ? "text-foreground/90" : "text-rose-300"}`}>{l.ok ? l.reply : l.error}</p>
    {l.tool_calls?.length > 0 && <div className="mt-1 font-mono text-[10.5px] text-muted-foreground">{l.tool_calls.map((c) => c.call || c.name || JSON.stringify(c)).join(" · ")}</div>}
  </li>
);

export const EvidenceCard = ({ result }) => {
  const { kb, live, draft } = result;
  return (
    <section className="panel rise p-4" style={{ animationDelay: "120ms" }} data-testid="evidence-panel">
      <div className="eyebrow mb-3">Sources used</div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div data-testid="kb-guidance-column">
          <div className="mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-[0.14em] text-blue-400"><BookOpen className="h-3.5 w-3.5" />KB guidance · {kb.mode}</div>
          {kb.query && <div className="mb-2 rounded border border-[#202534] bg-[#0c0e12] px-2 py-1 font-mono text-[11px] text-blue-200" data-testid="kb-query-text">{kb.query}</div>}
          {kb.results.length ? <ul className="space-y-2">{kb.results.map((k) => <KbEntry key={k.ref} k={k} />)}</ul> : <p className="text-xs text-muted-foreground">No KB entries found</p>}
        </div>
        <div data-testid="live-lookup-column">
          <div className="mb-2 flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-[0.14em] text-violet-400"><Radio className="h-3.5 w-3.5" />Live lookups · {live.mode}</div>
          {live.lookups.length ? <ul className="space-y-2">{live.lookups.map((l) => <LiveEntry key={l.ref} l={l} />)}</ul> : <p className="text-xs text-muted-foreground">No live lookups</p>}
          {live.rejected?.length > 0 && (
            <ul className="mt-2 space-y-1" data-testid="rejected-lookups">
              {live.rejected.map((r, i) => <li key={i} className="flex gap-1.5 text-[11.5px] text-rose-300"><Ban className="mt-0.5 h-3 w-3 shrink-0" />{r.intent} {short(r.value)}: {r.reason}</li>)}
            </ul>
          )}
        </div>
      </div>
      {draft.claims?.length > 0 && (
        <div className="mt-4" data-testid="claims-table">
          <div className="eyebrow mb-2">What supports each claim</div>
          <table className="w-full text-[12.5px]">
            <tbody>{draft.claims.map((c, i) => (
              <tr key={i} className="border-t border-[#202534]">
                <td className="py-1.5 pr-3 text-foreground/90">{c.claim}</td>
                <td className="whitespace-nowrap py-1.5 font-mono text-[11px]">
                  {c.kb.map((r) => <span key={r} className="mr-1 rounded bg-blue-500/15 px-1 text-blue-300">{r}</span>)}
                  {c.live.map((r) => <span key={r} className="mr-1 rounded bg-violet-500/15 px-1 text-violet-300">{r}</span>)}
                  {!c.kb.length && !c.live.length && <span className="text-rose-300">unsupported</span>}
                </td>
              </tr>))}</tbody>
          </table>
        </div>
      )}
    </section>
  );
};
