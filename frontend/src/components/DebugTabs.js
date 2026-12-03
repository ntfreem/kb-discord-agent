import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";

const Pre = ({ children, testid }) => (
  <pre data-testid={testid} className="max-h-[520px] overflow-auto whitespace-pre-wrap break-words rounded-md border border-[#202534] bg-[#0c0e12] p-3 font-mono text-[11.5px] leading-relaxed text-foreground/85 scroll-thin">{children}</pre>
);
const j = (x) => JSON.stringify(x, null, 2);

const Prompt = ({ p }) => p ? (
  <div className="space-y-2">
    <div className="eyebrow">System</div><Pre>{p.system}</Pre>
    <div className="eyebrow">User</div><Pre>{p.user}</Pre>
    <div className="eyebrow">Model output · {p.ms} ms</div><Pre>{p.output}</Pre>
  </div>
) : <p className="text-xs text-muted-foreground">Not sent to the model.</p>;

export const DebugTabs = ({ result }) => (
  <section className="panel rise p-4" style={{ animationDelay: "160ms" }} data-testid="debug-panel">
    <div className="mb-2 flex flex-wrap items-center gap-x-4">
      <div className="eyebrow">Debug</div>
      <span className="font-mono text-[11px] text-muted-foreground" data-testid="debug-timings">{Object.entries(result.timings_ms || {}).map(([k, v]) => `${k} ${v}ms`).join(" · ")}</span>
    </div>
    <Tabs defaultValue="analyze">
      <TabsList className="flex h-auto flex-wrap justify-start bg-[#12151c]">
        <TabsTrigger value="analyze" data-testid="debug-tab-analyze">Reading prompt</TabsTrigger>
        <TabsTrigger value="draft" data-testid="debug-tab-draft">Draft prompt</TabsTrigger>
        <TabsTrigger value="live" data-testid="debug-tab-live">Live raw JSON</TabsTrigger>
        <TabsTrigger value="raw" data-testid="debug-tab-raw">Full result</TabsTrigger>
      </TabsList>
      <TabsContent value="analyze"><Prompt p={result.prompts?.analyze} /></TabsContent>
      <TabsContent value="draft"><Prompt p={result.prompts?.draft} /></TabsContent>
      <TabsContent value="live"><Pre testid="debug-live-json">{j(result.live)}</Pre></TabsContent>
      <TabsContent value="raw"><Pre testid="debug-raw-json">{j(result)}</Pre></TabsContent>
    </Tabs>
  </section>
);
