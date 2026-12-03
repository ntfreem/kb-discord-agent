import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";

export const PayloadInput = ({ json, setJson, jsonError, samples, sampleKey, onSample, model, setModel, models, dryRun, setDryRun }) => (
  <section className="panel p-4" data-testid="payload-input-panel">
    <div className="mb-3 flex items-center justify-between gap-2">
      <div>
        <div className="eyebrow">Input</div>
        <h2 className="text-base font-semibold">BridgeBot Discord payload</h2>
      </div>
      <Select value={sampleKey} onValueChange={onSample}>
        <SelectTrigger className="h-8 w-[260px] text-xs" data-testid="sample-select"><SelectValue placeholder="Load a sample conversation" /></SelectTrigger>
        <SelectContent>
          {samples.map((s) => <SelectItem key={s.key} value={s.key} data-testid={`sample-option-${s.key}`}>{s.label}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
    <Textarea value={json} onChange={(e) => setJson(e.target.value)} spellCheck={false} data-testid="payload-json-textarea"
      placeholder='{"instance_id": "demo", "channel_id": "...", "trigger_message_id": "...", "messages": [...]}'
      className="h-[300px] resize-y bg-[#0c0e12] font-mono text-[11.5px] leading-relaxed scroll-thin" />
    {jsonError && <p className="mt-1 text-xs text-rose-300" data-testid="payload-json-error">{jsonError}</p>}
    <div className="mt-3 flex flex-wrap items-center gap-4">
      <label className="flex items-center gap-2 text-xs text-muted-foreground">Model
        <Select value={model} onValueChange={setModel}>
          <SelectTrigger className="h-8 w-[180px] font-mono text-xs" data-testid="model-select"><SelectValue /></SelectTrigger>
          <SelectContent>{models.map((m) => <SelectItem key={m} value={m} data-testid={`model-option-${m}`}>{m}</SelectItem>)}</SelectContent>
        </Select>
      </label>
      <label className="flex items-center gap-2 text-xs text-muted-foreground">
        <Switch checked={dryRun} onCheckedChange={setDryRun} data-testid="dry-run-switch" />Test mode (don't save run)
      </label>
    </div>
  </section>
);
