"use client";

import { ArrowRight, History, ShieldAlert } from "lucide-react";

import type {
  ResearchChangeReport,
  ResearchRunSummary,
  ResearchThesis,
} from "@/types/research";

interface ThesisAndChangesPanelProps {
  thesis: ResearchThesis | null;
  changes: ResearchChangeReport | null;
  history: ResearchRunSummary[];
  onSelectEvidence?: (evidenceId: string) => void;
}

export function ThesisAndChangesPanel({
  thesis,
  changes,
  history,
  onSelectEvidence,
}: ThesisAndChangesPanelProps) {
  return (
    <div className="space-y-5">
      {thesis && (
        <section className="rd-card p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-[15px] font-semibold text-white">
              Final Research Thesis
              <span className="ml-2 rounded-full bg-[#1d223b] px-2.5 py-0.5 text-[11px] font-normal capitalize text-cyan-300">
                {thesis.research_horizon.replaceAll("_", " ")}
              </span>
            </h3>
            <span className="text-xs text-slate-400">
              {thesis.key_evidence_ids.length} key evidence citations
            </span>
          </div>

          {thesis.key_evidence_ids.length > 0 && (
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {thesis.key_evidence_ids.map((eid) => (
                <button
                  key={eid}
                  type="button"
                  onClick={() => onSelectEvidence?.(eid)}
                  className="rounded-md bg-[#1d223b] px-2 py-0.5 font-mono text-[10px] text-cyan-300 transition hover:bg-cyan-500/20"
                  title="Jump to evidence in Evidence Explorer"
                >
                  {eid}
                </button>
              ))}
            </div>
          )}

          <p className="mt-3 text-sm leading-relaxed text-slate-200">
            {thesis.executive_summary}
          </p>

          <div className="mt-4 rounded-xl border border-cyan-400/25 bg-gradient-to-r from-indigo-950/60 via-[#151c38] to-cyan-950/40 p-4 text-sm font-medium text-cyan-50">
            {thesis.thesis_statement}
          </div>

          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <div className="rd-inset p-4">
              <h4 className="text-xs font-semibold text-cyan-300">
                Key Facts &amp; Calculations
              </h4>
              <ul className="mt-2 space-y-1.5 text-xs text-slate-300">
                {[...thesis.fact_highlights, ...thesis.calculation_highlights]
                  .slice(0, 6)
                  .map((line) => (
                    <li key={line}>• {line}</li>
                  ))}
              </ul>
            </div>
            <div className="rd-inset p-4">
              <h4 className="text-xs font-semibold text-amber-300">
                Hypotheses &amp; Open Questions
              </h4>
              <ul className="mt-2 space-y-1.5 text-xs text-slate-300">
                {thesis.hypotheses.map((h) => (
                  <li key={h.id}>
                    • <span className="font-mono text-[11px] text-cyan-300">[{h.verdict}]</span>{" "}
                    {h.statement}
                  </li>
                ))}
                {thesis.open_questions.slice(0, 3).map((q) => (
                  <li key={q} className="text-amber-200/90">
                    ? {q}
                  </li>
                ))}
              </ul>
            </div>
          </div>

          <div className="rd-inset mt-4 flex items-start gap-2.5 p-3.5 text-[11px] text-slate-400">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
            <span>{thesis.disclaimer}</span>
          </div>
        </section>
      )}

      <section className="rd-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-[15px] font-semibold text-white">
            <History className="h-4 w-4 text-cyan-300" />
            Research Change Detector
          </h3>
          {changes?.has_previous_run && changes.previous_run_id && (
            <span className="font-mono text-[11px] text-slate-400">
              {changes.previous_run_id.slice(0, 8)} → {changes.current_run_id.slice(0, 8)}
            </span>
          )}
        </div>

        {!changes ? (
          <p className="mt-2 text-xs text-slate-400">Change tracking unavailable.</p>
        ) : !changes.has_previous_run ? (
          <p className="mt-2 text-xs text-slate-400">{changes.summary}</p>
        ) : (
          <div className="mt-3 space-y-4">
            <p className="text-xs text-slate-200">{changes.summary}</p>

            {/* Previous vs Current Executive Summary Cards */}
            <div className="grid gap-3 sm:grid-cols-3 text-xs">
              <div className="rd-inset p-3.5">
                <div className="text-[11px] text-slate-400">Confidence Change</div>
                <div className="mt-1 flex items-center gap-2 font-medium tabular-nums text-slate-100">
                  <span>
                    {changes.previous_confidence_score !== null &&
                    changes.previous_confidence_score !== undefined
                      ? `${changes.previous_confidence_score.toFixed(1)}`
                      : "N/A"}
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 text-slate-500" />
                  <span className="text-cyan-300">
                    {changes.current_confidence_score !== null &&
                    changes.current_confidence_score !== undefined
                      ? `${changes.current_confidence_score.toFixed(1)}`
                      : "N/A"}
                  </span>
                  {changes.confidence_delta !== null && (
                    <span
                      className={`ml-auto text-[11px] ${
                        changes.confidence_delta >= 0 ? "text-emerald-300" : "text-rose-300"
                      }`}
                    >
                      {changes.confidence_delta >= 0 ? "+" : ""}
                      {changes.confidence_delta.toFixed(1)} pts
                    </span>
                  )}
                </div>
              </div>

              <div className="rd-inset p-3.5">
                <div className="text-[11px] text-slate-400">Judge Verdict</div>
                <div className="mt-1 flex items-center gap-2 font-medium text-slate-100">
                  <span className="uppercase">{changes.previous_verdict_side ?? "N/A"}</span>
                  <ArrowRight className="h-3.5 w-3.5 text-slate-500" />
                  <span className="uppercase text-cyan-300">
                    {changes.current_verdict_side ?? "N/A"}
                  </span>
                  {changes.verdict_shifted && (
                    <span className="ml-auto rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] text-amber-300">
                      Shifted
                    </span>
                  )}
                </div>
              </div>

              <div className="rd-inset p-3.5">
                <div className="text-[11px] text-slate-400">Evidence Pool</div>
                <div className="mt-1 flex items-center gap-2 font-medium tabular-nums text-slate-100">
                  <span>{changes.previous_evidence_count ?? "N/A"}</span>
                  <ArrowRight className="h-3.5 w-3.5 text-slate-500" />
                  <span className="text-cyan-300">{changes.current_evidence_count ?? "N/A"}</span>
                  <span className="ml-auto text-[11px] text-slate-400">
                    +{changes.new_evidence_claims.length} new claim(s)
                  </span>
                </div>
              </div>
            </div>

            {changes.metric_deltas.length > 0 && (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {changes.metric_deltas.map((d) => (
                  <div key={d.metric_name} className="rd-inset p-3 text-xs">
                    <div className="text-[11px] text-slate-400">{d.metric_name}</div>
                    <div className="mt-1 flex items-center gap-1.5 text-[11px] tabular-nums text-slate-400">
                      <span>Prev: {d.previous_value?.toLocaleString() ?? "N/A"}</span>
                      <ArrowRight className="h-3 w-3" />
                      <span className="font-medium text-slate-100">
                        Curr: {d.current_value?.toLocaleString() ?? "N/A"} {d.unit ?? ""}
                      </span>
                    </div>
                    <div
                      className={`mt-1 text-[11px] tabular-nums ${
                        (d.delta ?? 0) >= 0 ? "text-cyan-300" : "text-rose-400"
                      }`}
                    >
                      {(d.delta ?? 0) >= 0 ? "+" : ""}
                      {d.delta} {d.delta_pct !== null ? `(${d.delta_pct}%)` : ""}
                      {d.material ? " · Material" : ""}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Risks, Evidence & Thesis Changes */}
            <div className="grid gap-3 md:grid-cols-2 text-xs">
              <div className="rd-inset p-3.5">
                <h4 className="font-semibold text-rose-300">
                  Risk Changes ({changes.new_risks.length} new /{" "}
                  {changes.resolved_or_dropped_risks.length} resolved)
                </h4>
                {changes.new_risks.length === 0 &&
                changes.resolved_or_dropped_risks.length === 0 ? (
                  <p className="mt-1.5 text-slate-400">No risk changes detected.</p>
                ) : (
                  <ul className="mt-2 space-y-1 text-slate-300">
                    {changes.new_risks.map((r) => (
                      <li key={`new-${r}`} className="text-rose-200">
                        + New Risk: {r}
                      </li>
                    ))}
                    {changes.resolved_or_dropped_risks.map((r) => (
                      <li key={`old-${r}`} className="text-emerald-300">
                        − Resolved/Dropped: {r}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="rd-inset p-3.5">
                <h4 className="font-semibold text-cyan-300">
                  New Evidence &amp; Catalysts ({changes.new_evidence_claims.length})
                </h4>
                {changes.new_evidence_claims.length === 0 && changes.new_catalysts.length === 0 ? (
                  <p className="mt-1.5 text-slate-400">No new evidence claims detected.</p>
                ) : (
                  <ul className="mt-2 space-y-1 text-slate-300">
                    {changes.new_catalysts.map((c) => (
                      <li key={`cat-${c}`} className="text-cyan-200">
                        + Catalyst: {c}
                      </li>
                    ))}
                    {changes.new_evidence_claims.slice(0, 5).map((claim) => (
                      <li key={claim}>• {claim}</li>
                    ))}
                  </ul>
                )}
              </div>
            </div>

            {(changes.previous_thesis_statement || changes.current_thesis_statement) && (
              <div className="grid gap-3 md:grid-cols-2 text-xs">
                <div className="rd-inset p-3.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Previous Thesis Conclusion
                  </div>
                  <p className="mt-1.5 text-slate-300">
                    {changes.previous_thesis_statement ?? "Unavailable in prior run."}
                  </p>
                </div>
                <div className="rd-inset p-3.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
                    Current Thesis Conclusion
                  </div>
                  <p className="mt-1.5 text-slate-200">
                    {changes.current_thesis_statement ?? "Unavailable in current run."}
                  </p>
                </div>
              </div>
            )}
          </div>
        )}

        {history.length > 0 && (
          <div className="mt-4 border-t border-white/10 pt-3">
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Recorded Runs for {history[0].ticker} ({history.length})
            </h4>
            <div className="mt-2 space-y-1.5 text-xs text-slate-400">
              {history.slice(0, 5).map((item) => (
                <div key={item.research_run_id} className="flex justify-between tabular-nums">
                  <span>
                    {item.created_at.slice(0, 19).replace("T", " ")}Z · {item.status}
                  </span>
                  <span className="text-slate-300">
                    Confidence:{" "}
                    {item.confidence_score !== null ? `${item.confidence_score}/100` : "—"}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
