import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { api } from "../lib/api";
import type { AppConfig } from "../lib/types";

function navClass({ isActive }: { isActive: boolean }): string {
  return [
    "rounded-lg px-3 py-1.5 text-sm font-medium transition",
    isActive ? "bg-ink-800 text-white" : "text-ink-300 hover:text-white hover:bg-ink-800/60",
  ].join(" ");
}

export function Layout() {
  const [config, setConfig] = useState<AppConfig | null>(null);

  useEffect(() => {
    api.getConfig().then(setConfig).catch(() => setConfig(null));
  }, []);

  return (
    <div className="min-h-full">
      <header className="sticky top-0 z-10 border-b border-ink-800 bg-ink-950/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
          <NavLink to="/" className="flex items-center gap-2">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-600 font-bold text-white">
              PR
            </span>
            <div className="leading-tight">
              <div className="font-semibold text-white">PRSense</div>
              <div className="text-[11px] text-ink-400">repo-aware code review</div>
            </div>
          </NavLink>

          <nav className="flex items-center gap-1">
            <NavLink to="/" end className={navClass}>
              Reviews
            </NavLink>
            <NavLink to="/dashboard" className={navClass}>
              Dashboard
            </NavLink>
            <NavLink to="/new" className="btn-primary ml-2">
              + New review
            </NavLink>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>

      <footer className="mx-auto max-w-6xl px-4 py-8 text-xs text-ink-500">
        {config ? (
          <span>
            provider: <span className="text-ink-300">{config.review_provider}</span>
            {config.external_provider_available ? " (external available)" : ""} · execution:{" "}
            <span className="text-ink-300">{config.execution_mode}</span> · storage:{" "}
            <span className="text-ink-300">{config.storage}</span>
          </span>
        ) : (
          <span>PRSense — local heuristic reviewer</span>
        )}
      </footer>
    </div>
  );
}


