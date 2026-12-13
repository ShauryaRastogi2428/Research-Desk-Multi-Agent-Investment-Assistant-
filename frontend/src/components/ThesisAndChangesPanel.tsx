"use client";

import { History, ShieldAlert } from "lucide-react";

import type {
  ResearchChangeReport,
  ResearchRunSummary,
  ResearchThesis,
} from "@/types/research";

interface ThesisAndChangesPanelProps {
  thesis: ResearchThesis | null;
  changes: ResearchChangeReport | null;
  history: ResearchRunSummary[];
}

export function ThesisAndChangesPanel({
  thesis,
  changes,
  history,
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
        <h3 className="flex items-center gap-2 text-[15px] font-semibold text-white">
          <History className="h-4 w-4 text-cyan-300" />
          What Changed Since Last Run?
        </h3>

        {!changes ? (
          <p className="mt-2 text-xs text-slate-400">Change tracking unavailable.</p>
        ) : !changes.has_previous_run ? (
          <p className="mt-2 text-xs text-slate-400">{changes.summary}</p>
        ) : (
          <div className="mt-3 space-y-3">
            <p className="text-xs text-slate-200">{changes.summary}</p>
            {changes.metric_deltas.length > 0 && (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {changes.metric_deltas.map((d) => (
                  <div key={d.metric_name} className="rd-inset p-3 text-xs">
                    <div className="text-[11px] text-slate-400">{d.metric_name}</div>
                    <div className="mt-1 font-medium tabular-nums text-slate-100">
                      {d.current_value?.toLocaleString()} {d.unit ?? ""}
                    </div>
                    <div
                      className={`text-[11px] tabular-nums ${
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
