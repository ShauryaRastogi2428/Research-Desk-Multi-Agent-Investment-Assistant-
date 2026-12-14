"use client";

import { Scale, TrendingDown, TrendingUp } from "lucide-react";

import type { DebateArgument, JudgeVerdict } from "@/types/research";

interface DebatePanelProps {
  bullArguments: DebateArgument[];
  bearArguments: DebateArgument[];
  judgeVerdict: JudgeVerdict | null;
  onSelectEvidence?: (evidenceId: string) => void;
}

export function DebatePanel({
  bullArguments,
  bearArguments,
  judgeVerdict,
  onSelectEvidence,
}: DebatePanelProps) {
  return (
    <section className="space-y-4">
      {judgeVerdict && (
        <div className="rd-card p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="flex items-center gap-2 text-sm font-semibold text-white">
              <Scale className="h-4 w-4 text-cyan-300" />
              Judge Verdict
              <span className="rounded-full bg-cyan-500/15 px-2.5 py-0.5 text-[11px] font-medium uppercase tracking-wide text-cyan-300 ring-1 ring-cyan-400/30">
                {judgeVerdict.stronger_side}
              </span>
            </span>
            <span className="text-xs tabular-nums text-slate-300">
              Bull Score: <strong className="text-cyan-300">{judgeVerdict.bull_evidence_score.toFixed(2)}</strong>
              <span className="mx-2 text-slate-600">|</span>
              Bear Score: <strong className="text-fuchsia-300">{judgeVerdict.bear_evidence_score.toFixed(2)}</strong>
            </span>
          </div>
          <p className="mt-2.5 text-sm text-slate-200">{judgeVerdict.summary}</p>
          <p className="mt-1.5 text-xs text-amber-300/90">{judgeVerdict.uncertainty_preserved}</p>
          {judgeVerdict.unsupported_or_weak_claims.length > 0 && (
            <p className="mt-1.5 text-xs text-rose-300">
              Weak/Uncited Claims: {judgeVerdict.unsupported_or_weak_claims.join(" | ")}
            </p>
          )}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rd-card p-5">
          <h3 className="flex items-center gap-2 text-[15px] font-semibold text-white">
            <TrendingUp className="h-4 w-4 text-cyan-300" />
            Bull Case
            <span className="ml-auto text-xs font-normal text-slate-400">
              {bullArguments.length} arguments
            </span>
          </h3>
          <div className="mt-4 space-y-3">
            {bullArguments.map((arg) => (
              <article key={arg.id} className="rd-inset p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-cyan-200">
                    #{arg.rank} {arg.title}
                  </span>
                  <span className="rounded-full bg-cyan-500/10 px-2 py-0.5 text-[11px] tabular-nums text-cyan-300">
                    {(arg.strength * 100).toFixed(0)}%
                  </span>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{arg.claim}</p>
                {arg.assumptions.length > 0 && (
                  <p className="mt-1.5 text-[11px] text-slate-400">
                    Assumptions: {arg.assumptions.join(" ")}
                  </p>
                )}
                {arg.evidence_ids.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {arg.evidence_ids.map((eid) => (
                      <button
                        key={eid}
                        type="button"
                        onClick={() => onSelectEvidence?.(eid)}
                        className="rounded-md bg-[#1d223b] px-2 py-0.5 font-mono text-[10px] text-cyan-300 transition hover:bg-cyan-500/20"
                        title="View evidence in Evidence Explorer"
                      >
                        {eid}
                      </button>
                    ))}
                  </div>
                )}
              </article>
            ))}
          </div>
        </div>

        <div className="rd-card p-5">
          <h3 className="flex items-center gap-2 text-[15px] font-semibold text-white">
            <TrendingDown className="h-4 w-4 text-fuchsia-400" />
            Bear Case
            <span className="ml-auto text-xs font-normal text-slate-400">
              {bearArguments.length} arguments
            </span>
          </h3>
          <div className="mt-4 space-y-3">
            {bearArguments.map((arg) => (
              <article key={arg.id} className="rd-inset p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-fuchsia-200">
                    #{arg.rank} {arg.title}
                  </span>
                  <span className="rounded-full bg-fuchsia-500/10 px-2 py-0.5 text-[11px] tabular-nums text-fuchsia-300">
                    {arg.risk_nature ? `${arg.risk_nature} · ` : ""}
                    {(arg.strength * 100).toFixed(0)}%
                  </span>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{arg.claim}</p>
                {arg.downside_mechanism && (
                  <p className="mt-1.5 text-[11px] text-amber-300/90">
                    Mechanism: {arg.downside_mechanism}
                  </p>
                )}
                {arg.evidence_ids.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {arg.evidence_ids.map((eid) => (
                      <button
                        key={eid}
                        type="button"
                        onClick={() => onSelectEvidence?.(eid)}
                        className="rounded-md bg-[#1d223b] px-2 py-0.5 font-mono text-[10px] text-fuchsia-300 transition hover:bg-fuchsia-500/20"
                        title="View evidence in Evidence Explorer"
                      >
                        {eid}
                      </button>
                    ))}
                  </div>
                )}
              </article>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
