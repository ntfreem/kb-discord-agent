import { NavLink } from "react-router-dom";
import { Database, History, MessagesSquare, Terminal } from "lucide-react";

const nav = [
  { to: "/", label: "Workbench", icon: Terminal, testid: "nav-workbench" },
  { to: "/kb", label: "Knowledge Base", icon: Database, testid: "nav-kb" },
  { to: "/runs", label: "Run history", icon: History, testid: "nav-runs" },
];

const Pill = ({ ok, label, testid, mock }) => (
  <span data-testid={testid} className="hidden md:inline-flex items-center gap-1.5 rounded border border-[#282d3d] bg-[#12151c] px-2 py-1 font-mono text-[11px] text-muted-foreground">
    <span className={`h-1.5 w-1.5 rounded-full ${!ok ? "bg-rose-500" : mock ? "bg-amber-400" : "bg-emerald-400 pulse-dot"}`} />
    {label}
  </span>
);

export const Header = ({ health }) => (
  <header className="sticky top-0 z-30 border-b border-[#282d3d] bg-[#12151c]/90 backdrop-blur-md">
    <div className="mx-auto flex h-14 max-w-[1720px] items-center gap-6 px-4 sm:px-6">
      <div className="flex items-center gap-2.5" data-testid="app-brand">
        <div className="flex h-8 w-8 items-center justify-center rounded-md border border-blue-500/40 bg-blue-500/10">
          <MessagesSquare className="h-4 w-4 text-blue-400" />
        </div>
        <div className="leading-tight">
          <div className="font-display text-[15px] font-semibold">BridgeBot Discord Draft Agent</div>
          <div className="eyebrow !text-[9px]">conversation · evidence · draft for review</div>
        </div>
      </div>
      <nav className="flex items-center gap-1">
        {nav.map(({ to, label, icon: Icon, testid }) => (
          <NavLink key={to} to={to} end data-testid={testid}
            className={({ isActive }) => `flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm transition-colors ${isActive ? "bg-[#1e222e] text-foreground" : "text-muted-foreground hover:text-foreground hover:bg-[#181b24]"}`}>
            <Icon className="h-3.5 w-3.5" />{label}
          </NavLink>
        ))}
      </nav>
      <div className="ml-auto flex items-center gap-2">
        <Pill testid="health-kb" ok={health?.kb?.connected} mock={health?.kb?.mode === "mock"} label={`kb: ${health?.kb?.mode || "…"}`} />
        <Pill testid="health-gridscan" ok={health?.gridscan?.ok} mock={health?.gridscan?.mode === "mock"} label={`gridscan: ${health?.gridscan?.mode || "…"}`} />
        <Pill testid="health-llm" ok={health?.llm_key_configured} label={health?.default_model || "llm …"} />
      </div>
    </div>
  </header>
);
