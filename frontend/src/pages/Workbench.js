import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { AlertOctagon, BookOpen, GitBranch, Loader2, PenLine, Play, Radio } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, errorText } from "@/lib/api";
import { PayloadInput } from "@/components/PayloadInput";
import { ConversationView, Message } from "@/components/Conversation";
import { DraftCard } from "@/components/DraftCard";
import { ReadingCard, IdentifiersCard } from "@/components/ReadingCards";
import { EvidenceCard } from "@/components/EvidenceCard";
import { DebugTabs } from "@/components/DebugTabs";

const STAGES = [
  { label: "Separating the conversation by reply and thread boundaries", icon: GitBranch },
  { label: "Working out what still needs an answer", icon: PenLine },
  { label: "Searching the KB and running live lookups", icon: BookOpen },
  { label: "Drafting the reply from the evidence", icon: Radio },
];

const Stepper = ({ stage }) => (
  <section className="panel p-6" data-testid="draft-progress">
    <div className="eyebrow mb-4">Running agent</div>
    <ol className="space-y-3">
      {STAGES.map(({ label, icon: Icon }, i) => (
        <li key={label} className={`flex items-center gap-3 text-sm transition-opacity ${i <= stage ? "opacity-100" : "opacity-35"}`}>
          {i === stage ? <Loader2 className="h-4 w-4 animate-spin text-blue-400" /> : <Icon className={`h-4 w-4 ${i < stage ? "text-emerald-400" : "text-muted-foreground"}`} />}
          {label}
        </li>
      ))}
    </ol>
  </section>
);

const Empty = ({ onSample }) => (
  <section className="panel flex flex-col items-start gap-4 p-8" data-testid="results-empty-state">
    <div className="eyebrow">Pipeline</div>
    <div className="flex flex-wrap items-center gap-2 font-mono text-[12px] text-muted-foreground">
      {["discord messages", "conversation boundary", "unresolved question", "KB + live lookups", "draft | Needs agent review | skip"].map((s, i, a) => (
        <span key={s} className="flex items-center gap-2"><span className="rounded border border-[#282d3d] bg-[#12151c] px-2 py-1 text-foreground/85">{s}</span>{i < a.length - 1 && <span className="text-blue-400">→</span>}</span>
      ))}
    </div>
    <p className="max-w-xl text-sm text-muted-foreground">Paste a BridgeBot payload (recent channel messages and the trigger message id) or load a sample. The agent keeps unrelated chatter out, works out what still needs an answer, and drafts a reply backed by KB guidance and live chain data.</p>
    <Button onClick={onSample} data-testid="load-first-sample-button" className="bg-blue-600 hover:bg-blue-700">Load the NIGHT sample</Button>
  </section>
);

const Preview = ({ parsed }) => parsed?.messages?.length ? (
  <section className="panel p-4" data-testid="payload-preview">
    <div className="eyebrow mb-2">Messages in payload · {parsed.messages.length}</div>
    <div className="max-h-[420px] space-y-2 overflow-auto scroll-thin">
      {parsed.messages.map((m) => <Message key={m.id} m={{ ...m, author_name: m.author?.name || m.author_name, thread_id: m.thread_id, is_trigger: String(m.id) === String(parsed.trigger_message_id) }} />)}
    </div>
  </section>
) : null;

export default function Workbench({ health }) {
  const [params] = useSearchParams();
  const [samples, setSamples] = useState([]);
  const [sampleKey, setSampleKey] = useState("");
  const [json, setJson] = useState("");
  const [model, setModel] = useState("claude-sonnet-5-5");
  const [dryRun, setDryRun] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState(0);

  useEffect(() => { api.samples().then(setSamples).catch(() => {}); }, []);
  useEffect(() => { if (health?.default_model) setModel(health.default_model); }, [health?.default_model]);
  useEffect(() => {
    const id = params.get("run");
    if (!id) return;
    api.run(id).then((r) => {
      const { model: m, dry_run, ...req } = r.request;
      setJson(JSON.stringify(req, null, 2)); setModel(m || "claude-sonnet-5-5");
      setResult(r.result); setError(r.error || "");
    }).catch((e) => toast.error(errorText(e)));
  }, [params]);

  const parsed = useMemo(() => {
    if (!json.trim()) return { value: null, err: "" };
    try { return { value: JSON.parse(json), err: "" }; } catch (e) { return { value: null, err: `Invalid JSON: ${e.message}` }; }
  }, [json]);

  const loadSample = (key) => {
    const s = samples.find((x) => x.key === key);
    if (!s) return;
    setSampleKey(key); setJson(JSON.stringify(s.payload, null, 2)); setResult(null); setError("");
    toast.success(`Loaded: ${s.label}`);
  };

  const run = async () => {
    if (!parsed.value) return toast.error(parsed.err || "Paste or load a payload first");
    setLoading(true); setError(""); setResult(null); setStage(0);
    const timer = setInterval(() => setStage((x) => Math.min(x + 1, STAGES.length - 1)), 7000);
    const t0 = performance.now();
    try {
      const r = await api.draft({ ...parsed.value, model, dry_run: dryRun });
      setResult(r);
      toast.success(`Agent finished in ${((performance.now() - t0) / 1000).toFixed(1)}s`);
    } catch (e) {
      setError(errorText(e)); toast.error(errorText(e));
    } finally { clearInterval(timer); setLoading(false); }
  };

  return (
    <div className="flex flex-col gap-4 lg:flex-row">
      <div className="flex w-full flex-col gap-4 lg:w-[40%] lg:sticky lg:top-[72px] lg:self-start">
        <PayloadInput json={json} setJson={setJson} jsonError={parsed.err} samples={samples} sampleKey={sampleKey} onSample={loadSample}
          model={model} setModel={setModel} models={health?.models || ["claude-sonnet-5-5"]} dryRun={dryRun} setDryRun={setDryRun} />
        <Button onClick={run} disabled={loading || !parsed.value} data-testid="run-agent-button"
          className="h-11 bg-blue-600 font-display text-[15px] font-semibold tracking-tight transition-transform hover:bg-blue-700 active:scale-[0.99]">
          {loading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Play className="mr-2 h-4 w-4" />}
          {loading ? "Running…" : "Run draft agent"}
        </Button>
        {result ? <ConversationView conversation={result.conversation} /> : <Preview parsed={parsed.value} />}
      </div>
      <div className="flex w-full flex-col gap-4 lg:w-[60%]">
        {(health?.kb?.mode === "mock" || health?.gridscan?.mode === "mock") && (
          <div className="rounded-md border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-xs text-amber-200" data-testid="mock-banner">
            MOCKED: {[health?.kb?.mode === "mock" && "KB (set KB_DATABASE_URL for your ParadeDB)", health?.gridscan?.mode === "mock" && "GridScan agent (set GRIDSCAN_AGENT_URL)"].filter(Boolean).join(" · ")}
          </div>
        )}
        {error && (
          <div className="flex items-start gap-2 rounded-md border border-rose-600/40 bg-rose-950/40 p-3 text-sm text-rose-200" data-testid="agent-error-alert">
            <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0" />{error}
          </div>
        )}
        {loading && <Stepper stage={stage} />}
        {!loading && !result && !error && <Empty onSample={() => samples[0] && loadSample(samples[0].key)} />}
        {result && (
          <>
            <DraftCard result={result} />
            <ReadingCard a={result.analysis} />
            <IdentifiersCard ids={result.identifiers} />
            {result.status !== "skipped" && <EvidenceCard result={result} />}
            <DebugTabs result={result} />
          </>
        )}
      </div>
    </div>
  );
}
