"use client";

import { useState } from "react";
import { ExternalLink, FileCheck2 } from "lucide-react";

import type { EvidenceItem } from "@/types/research";

interface EvidencePanelProps {
  evidence: EvidenceItem[];
}

export function EvidencePanel({ evidence }: EvidencePanelProps) {
  const [filterType, setFilterType] = useState<string>("ALL");

  const filtered =
    filterType === "ALL"
      ? evidence
      : evidence.filter((ev) => ev.claim_type === filterType);

  return (
    <section className="rd-card p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="flex items-center gap-2 text-[15px] font-semibold text-white">
          <FileCheck2 className="h-4 w-4 text-cyan-300" />
          Evidence Timeline
          <span className="text-xs font-normal text-slate-400">
            ({filtered.length} / {evidence.length})
          </span>
        </h3>
        <div className="flex flex-wrap gap-1.5 rounded-full bg-[#0e1120] p-1 ring-1 ring-white/5">
          {["ALL", "FACT", "CALCULATION"].map((ct) => (
            <button
              key={ct}
              type="button"
              onClick={() => setFilterType(ct)}
              className={`rounded-full px-3 py-1 text-[11px] font-medium transition ${
                filterType === ct
                  ? "bg-gradient-to-r from-indigo-500 to-cyan-400 text-white shadow-sm"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {ct}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4 max-h-96 space-y-2.5 overflow-y-auto pr-1">
        {filtered.map((ev) => (
          <div key={ev.id} className="rd-inset p-3.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="rounded-md bg-[#1d223b] px-2 py-0.5 font-mono text-[11px] text-cyan-300">
                  {ev.id}
                </span>
                <span className="rounded-full bg-indigo-500/15 px-2 py-0.5 text-[10px] font-semibold text-indigo-300">
                  {ev.claim_type}
                </span>
                <span className="text-[11px] text-slate-400">{ev.evidence_type}</span>
              </div>
              <span className="text-[11px] tabular-nums text-slate-400">
                Reliability {(ev.reliability * 100).toFixed(0)}%
              </span>
            </div>
            <p className="mt-2 text-slate-200">{ev.claim}</p>
            <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
              <span>Source: {ev.source_name}</span>
              <span>Date: {ev.source_date ? ev.source_date.slice(0, 10) : "undated"}</span>
              <span>Retrieved: {ev.retrieved_at.slice(0, 19).replace("T", " ")}Z</span>
              {ev.source_url && (
                <a
                  href={ev.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 text-cyan-300 hover:underline"
                >
                  Open Source <ExternalLink className="h-3 w-3" />
                </a>
              )}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
