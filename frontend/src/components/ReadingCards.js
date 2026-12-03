import { CheckCircle2, CircleHelp, PencilLine, ShieldCheck, ShieldX } from "lucide-react";
import { short } from "@/lib/api";

const List = ({ items, render, empty, testid }) => (
  items?.length ? <ul className="space-y-1.5" data-testid={testid}>{items.map(render)}</ul> : <p className="text-xs text-muted-foreground" data-testid={testid}>{empty}</p>
);

export const ReadingCard = ({ a }) => (
  <section className="panel rise p-4" style={{ animationDelay: "60ms" }} data-testid="reading-panel">
    <div className="eyebrow mb-3">What still needs an answer</div>
    <div className="mb-4 flex items-start gap-2 rounded-md border border-blue-500/30 bg-blue-500/5 p-3 text-sm text-blue-100" data-testid="unresolved-question">
      <CircleHelp className="mt-0.5 h-4 w-4 shrink-0 text-blue-400" />
      <span className="min-w-0 break-words [overflow-wrap:anywhere]">{a.unresolved_question || "Nothing unresolved"}{a.asked_by && <span className="ml-1 text-muted-foreground">· {a.asked_by}</span>}</span>
    </div>
    <div className="grid gap-4 md:grid-cols-2">
      <div>
        <div className="eyebrow mb-2">Already answered</div>
        <List testid="already-answered-list" items={a.already_answered} empty="Nothing answered yet"
          render={(x, i) => <li key={i} className="flex gap-2 text-[13px]"><CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" /><span className="min-w-0 break-all">{x.point} <span className="font-mono text-[10.5px] text-muted-foreground">{x.by} {x.ref}</span></span></li>} />
      </div>
      <div>
        <div className="eyebrow mb-2">Corrections</div>
        <List testid="corrections-list" items={a.corrections} empty="No corrections"
          render={(x, i) => <li key={i} className="flex gap-2 text-[13px]"><PencilLine className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" /><span className="min-w-0 break-all">{x.correction} <span className="font-mono text-[10.5px] text-muted-foreground">{x.ref}</span></span></li>} />
      </div>
    </div>
    {a.staff_answered && <p className="mt-3 text-xs text-emerald-300" data-testid="staff-answered-flag">Staff already answered in this conversation.</p>}
  </section>
);

const typeLabel = { payment_address: "payment address", stake_address: "stake address", tx_hash: "tx hash", block_hash: "block hash", ambiguous_hash: "hash (ambiguous)" };

export const IdentifiersCard = ({ ids }) => (
  <section className="panel rise p-4" style={{ animationDelay: "90ms" }} data-testid="identifiers-panel">
    <div className="eyebrow mb-1">Identifiers checked in code</div>
    <p className="mb-3 text-[11px] text-muted-foreground">bech32 checksum + CIP-19 header for addresses; wording around 64-hex values decides tx vs block hash.</p>
    <List testid="identifiers-list" items={ids} empty="No addresses or hashes in this conversation"
      render={(x) => (
        <li key={x.value} className="flex items-start gap-2 text-[12.5px]" data-testid={`identifier-${x.value.slice(0, 12)}`}>
          {x.valid ? <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" /> : <ShieldX className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-400" />}
          <span className="min-w-0">
            <span className="mr-1.5 rounded bg-[#1e222e] px-1.5 py-px font-mono text-[10px] text-muted-foreground">{typeLabel[x.type] || x.type}</span>
            <span className="break-all font-mono text-foreground/90" title={x.value}>{short(x.value)}</span>
            <span className="ml-1 font-mono text-[10.5px] text-amber-300">{x.ref}</span>
            <span className={`block text-[11px] ${x.valid ? "text-muted-foreground" : "text-rose-300"}`}>{x.detail}</span>
          </span>
        </li>
      )} />
  </section>
);
