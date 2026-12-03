import { Copy, ShieldAlert, ShieldCheck, SkipForward, MessageSquareQuote } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { STATUS } from "@/lib/api";

const icons = { draft: ShieldCheck, needs_review: ShieldAlert, skipped: SkipForward };

export const DraftCard = ({ result }) => {
  const d = result.draft;
  const Icon = icons[d.status] || ShieldAlert;
  const copy = () => navigator.clipboard.writeText(d.reply).then(() => toast.success("Draft copied")).catch(() => toast.error("Copy failed"));
  return (
    <section className="panel rise p-5" data-testid="draft-panel">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <span className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-semibold ${STATUS[d.status]?.tone}`} data-testid="draft-status-badge">
          <Icon className="h-3.5 w-3.5" />{STATUS[d.status]?.label}
        </span>
        <span className="font-mono text-[11px] text-muted-foreground" data-testid="draft-meta">{result.model} · {result.timings_ms?.total} ms{result.saved === false ? " · not saved" : ""}</span>
      </div>

      <div className="eyebrow mb-1.5 flex items-center gap-1.5"><MessageSquareQuote className="h-3 w-3" />Triggering message</div>
      <div className="mb-4 rounded-md border border-amber-500/40 bg-amber-500/5 p-3 text-sm" data-testid="trigger-message">
        <span className="mr-2 font-semibold">{result.trigger.author_name}</span>
        <span className="text-foreground/85">{result.trigger.content}</span>
      </div>

      <div className="eyebrow mb-1.5">Conversation summary</div>
      <p className="mb-4 text-sm leading-relaxed text-foreground/90" data-testid="conversation-summary">{result.analysis.summary}</p>

      <div className="mb-1.5 flex items-center justify-between">
        <div className="eyebrow">Proposed reply</div>
        {d.status === "draft" && <Button size="sm" variant="ghost" className="h-7 text-xs" onClick={copy} data-testid="copy-draft-button"><Copy className="mr-1 h-3.5 w-3.5" />Copy</Button>}
      </div>
      {d.status === "draft" ? (
        <div className="whitespace-pre-wrap rounded-md border border-[#282d3d] bg-[#0c0e12] p-4 text-[14px] leading-relaxed" data-testid="draft-reply-text">{d.reply}</div>
      ) : (
        <div className={`rounded-md border p-4 ${d.status === "skipped" ? "border-zinc-600/50 bg-zinc-900/60 text-zinc-300" : "border-rose-600/40 bg-rose-950/40 text-rose-200"}`} data-testid="draft-reply-text">
          <div className="font-display text-lg font-semibold">{d.status === "skipped" ? "No draft: skipped" : "Needs agent review"}</div>
        </div>
      )}
      {d.reason && <p className="mt-3 border-t border-[#202534] pt-2 text-xs text-muted-foreground" data-testid="draft-reason-text">{d.reason}</p>}
    </section>
  );
};
