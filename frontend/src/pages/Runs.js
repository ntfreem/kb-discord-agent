import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { api, errorText, STATUS } from "@/lib/api";

export default function Runs() {
  const [runs, setRuns] = useState(null);
  useEffect(() => { api.runs().then(setRuns).catch((e) => toast.error(errorText(e))); }, []);
  return (
    <section className="panel p-4" data-testid="runs-panel">
      <div className="eyebrow mb-3">Run history</div>
      {!runs ? <p className="text-sm text-muted-foreground">Loading…</p> : !runs.length ? <p className="text-sm text-muted-foreground" data-testid="runs-empty">No saved runs yet.</p> : (
        <table className="w-full text-[13px]">
          <thead className="text-left text-[11px] text-muted-foreground"><tr><th className="py-2 font-medium">When</th><th>Status</th><th>Model</th><th>Trigger</th><th /></tr></thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.id} className="border-t border-[#202534]" data-testid={`run-row-${r.id}`}>
                <td className="py-2 pr-3 font-mono text-[11px] text-muted-foreground">{r.created_at.replace("T", " ").slice(0, 19)}</td>
                <td className="pr-3"><span className={`rounded border px-1.5 py-px text-[11px] ${STATUS[r.status]?.tone}`}>{STATUS[r.status]?.label || r.status}</span></td>
                <td className="pr-3 font-mono text-[11px]">{r.model}</td>
                <td className="max-w-[520px] truncate pr-3 text-foreground/85">{r.trigger_preview || r.error}</td>
                <td><Link to={`/?run=${r.id}`} className="text-xs text-blue-400 hover:underline" data-testid={`run-open-${r.id}`}>Open</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
