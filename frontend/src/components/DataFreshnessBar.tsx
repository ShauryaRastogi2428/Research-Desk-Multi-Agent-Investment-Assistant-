"use client";

import { Clock, RefreshCw } from "lucide-react";

import type { DataFreshnessItem } from "@/types/research";

interface DataFreshnessBarProps {
  items: DataFreshnessItem[];
}

const BADGE_STYLES: Record<DataFreshnessItem["status"], string> = {
  fresh: "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-400/30",
  stale: "bg-amber-500/15 text-amber-300 ring-1 ring-amber-400/30",
  unavailable: "bg-slate-700/40 text-slate-400 ring-1 ring-white/10",
};

const LABEL_TEXT: Record<DataFreshnessItem["status"], string> = {
  fresh: "Fresh",
  stale: "Stale",
  unavailable: "Unavailable",
};

function formatTs(ts: string | null): string {
  if (!ts) return "No timestamp";
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return "Invalid timestamp";
  return `${d.toISOString().slice(0, 19).replace("T", " ")}Z`;
}

export function DataFreshnessBar({ items }: DataFreshnessBarProps) {
  if (!items || items.length === 0) {
    return (
      <section className="rd-card p-4 text-xs text-slate-400">
        <div className="flex items-center gap-2 font-medium text-slate-200">
          <Clock className="h-4 w-4 text-cyan-300" />
          Data Freshness
        </div>
        <p className="mt-1">Source freshness timestamps unavailable for this run.</p>
      </section>
    );
  }

  const freshCount = items.filter((i) => i.status === "fresh").length;
  const staleCount = items.filter((i) => i.status === "stale").length;

  return (
    <section className="rd-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
          <RefreshCw className="h-4 w-4 text-cyan-300" />
          Data Freshness Indicators
        </h3>
        <div className="flex items-center gap-2 text-[11px] text-slate-400">
          <span className="text-emerald-300">{freshCount} Fresh</span>
          <span>·</span>
          <span className="text-amber-300">{staleCount} Stale</span>
          <span>·</span>
          <span>{items.length - freshCount - staleCount} Unavailable</span>
        </div>
      </div>

      <div className="mt-3 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
        {items.map((item) => (
          <div key={item.source_key} className="rd-inset p-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium text-slate-200">{item.label}</span>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${BADGE_STYLES[item.status]}`}
              >
                {LABEL_TEXT[item.status]}
              </span>
            </div>
            <div className="mt-1.5 text-[11px] text-slate-400">{item.detail}</div>
            <div className="mt-1 font-mono text-[10px] text-slate-500">
              {formatTs(item.timestamp)}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
