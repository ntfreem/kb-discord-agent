import { CornerDownRight } from "lucide-react";

const roleTone = { staff: "text-emerald-300 border-emerald-500/30 bg-emerald-500/10", bot: "text-blue-300 border-blue-500/30 bg-blue-500/10", user: "text-muted-foreground border-[#282d3d] bg-[#12151c]" };

export const Message = ({ m, dim }) => (
  <div className={`rounded-md border px-3 py-2 transition-colors ${m.is_trigger ? "border-amber-500/50 bg-amber-500/5" : "border-[#202534] bg-[#12151c]"} ${dim ? "opacity-45" : ""}`}
    data-testid={`message-${m.id}`}>
    <div className="mb-1 flex flex-wrap items-center gap-2 text-[11px]">
      {m.ref && <span className="font-mono text-amber-300">[{m.ref}]</span>}
      <span className="font-semibold text-foreground">{m.author_name}</span>
      {m.role && <span className={`rounded border px-1.5 py-px font-mono text-[10px] ${roleTone[m.role]}`}>{m.role}</span>}
      <span className="font-mono text-muted-foreground">{(m.created_at || "").replace("T", " ").replace(":00Z", "")}</span>
      {m.thread_id && <span className="font-mono text-cyan-400/80">thread {m.thread_id}</span>}
      {m.is_trigger && <span className="rounded bg-amber-500/20 px-1.5 py-px text-[10px] font-bold uppercase tracking-wider text-amber-300">trigger</span>}
    </div>
    {(m.link || m.reason) && (
      <div className="mb-1 flex items-center gap-1 font-mono text-[10.5px] text-muted-foreground">
        <CornerDownRight className="h-3 w-3" />{m.reason || m.link}
      </div>
    )}
    <div className="whitespace-pre-wrap break-words text-[13px] leading-relaxed text-foreground/90">{m.content}</div>
  </div>
);

export const ConversationView = ({ conversation }) => (
  <section className="panel rise p-4" data-testid="conversation-panel">
    <div className="mb-3 flex items-center justify-between">
      <div><div className="eyebrow">Conversation read</div>
        <p className="text-[11px] text-muted-foreground">Boundary: <span className="font-mono text-foreground/80" data-testid="conversation-boundary">{conversation.boundary}</span> · {conversation.included.length} included · {conversation.excluded.length} excluded</p></div>
    </div>
    <div className="space-y-2" data-testid="conversation-included">
      {conversation.included.map((m) => <Message key={m.id} m={m} />)}
    </div>
    {conversation.excluded.length > 0 && (
      <div className="mt-4" data-testid="conversation-excluded">
        <div className="eyebrow mb-2">Kept apart (unrelated)</div>
        <div className="space-y-2">{conversation.excluded.map((m) => <Message key={m.id} m={m} dim />)}</div>
      </div>
    )}
  </section>
);
