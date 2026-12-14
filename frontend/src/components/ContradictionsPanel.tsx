"use client";

import { AlertTriangle } from "lucide-react";

import type { Contradiction } from "@/types/research";

interface ContradictionsPanelProps {
  contradictions: Contradiction[];
  onSelectEvidence?: (evidenceId: string) => void;
}

export function ContradictionsPanel({
  contradictions,
  onSelectEvidence,
}: ContradictionsPanelProps) {
  return (
    <section className="rd-card p-6">
      <div className="flex items-center justify-between">
        <h3 className="flex items-center gap-2 text-[15px] font-semibold text-white">
          <AlertTriangle className="h-4 w-4 text-amber-400" />
          Contradictions &amp; Open Questions
        </h3>
        <span className="text-xs text-slate-400">{contradictions.length} detected</span>
      </div>

      {contradictions.length === 0 ? (
        <p className="mt-3 text-xs text-slate-400">
          No material cross-source or cross-agent contradictions detected in this run.
        </p>
      ) : (
        <div className="mt-4 space-y-3">
          {contradictions.map((c) => (
            <div key={c.id} className="rd-inset p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-medium text-amber-200">{c.title}</span>
                <div className="flex items-center gap-2 text-[11px]">
                  <span className="rounded-full bg-[#1d223b] px-2.5 py-0.5 text-slate-300">
                    {c.contradiction_type.replaceAll("_", " ")}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 font-medium ${
                      c.severity === "high"
                        ? "bg-rose-500/15 text-rose-300"
                        : "bg-amber-500/15 text-amber-300"
                    }`}
                  >
                    {c.severity} · {c.status}
                  </span>
                </div>
              </div>
              <div className="mt-3 grid gap-2.5 text-xs md:grid-cols-2">
                <div className="rounded-lg bg-[#161a30] p-3 ring-1 ring-white/5">
                  <span className="font-semibold text-cyan-300">{c.agent_a}:</span>{" "}
                  <span className="text-slate-300">{c.claim_a}</span>
                </div>
                <div className="rounded-lg bg-[#161a30] p-3 ring-1 ring-white/5">
                  <span className="font-semibold text-fuchsia-300">{c.agent_b}:</span>{" "}
                  <span className="text-slate-300">{c.claim_b}</span>
                </div>
              </div>
              <p className="mt-2.5 text-xs text-slate-300">{c.explanation}</p>
              <p className="mt-1 text-xs text-cyan-300/90">
                Open Question: {c.investigation_question}
              </p>
              {c.evidence_ids.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {c.evidence_ids.map((eid) => (
                    <button
                      key={eid}
                      type="button"
                      onClick={() => onSelectEvidence?.(eid)}
                      className="rounded-md bg-[#1d223b] px-2 py-0.5 font-mono text-[10px] text-amber-300 transition hover:bg-amber-500/20"
                      title="View evidence in Evidence Explorer"
                    >
                      {eid}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
