"use client";

import type { ConfidenceBreakdown } from "@/types/research";

interface ConfidencePanelProps {
  confidence: ConfidenceBreakdown | null;
}

const SHORT_LABELS: Record<string, string> = {
  "Evidence Completeness": "Completeness",
  "Source Quality": "Quality",
  "Data Freshness": "Freshness",
  "Cross-Source Agreement": "Agreement",
  "Calculation Consistency": "Consistency",
  "Contradiction Burden": "Clarity",
};

export function ConfidencePanel({ confidence }: ConfidencePanelProps) {
  if (!confidence) {
    return (
      <div className="rd-card p-6 text-xs text-slate-400">
        Research Confidence Score unavailable.
      </div>
    );
  }

  const scoreColor =
    confidence.total_score >= 75
      ? "text-cyan-300"
      : confidence.total_score >= 50
        ? "text-amber-300"
        : "text-rose-400";

  return (
    <section className="rd-card p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-[15px] font-semibold text-white">
            Research Confidence Dimensions
          </h3>
          <p className="mt-0.5 text-xs text-slate-400">{confidence.disclaimer}</p>
        </div>
        <div className="flex items-center gap-4 text-xs text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-cyan-300" /> Score
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-[#2a3052]" /> Max Capacity
          </span>
          <span className={`ml-2 text-2xl font-semibold tabular-nums ${scoreColor}`}>
            {confidence.total_score.toFixed(1)}
            <span className="text-xs font-normal text-slate-400"> / 100</span>
          </span>
        </div>
      </div>

      {/* Vertical Capsule Bars inspired by reference */}
      <div className="mt-6 grid grid-cols-3 gap-4 sm:grid-cols-6">
        {confidence.dimensions.map((dim) => {
          const pct = Math.max(8, Math.min(100, Math.round((dim.score / dim.max_score) * 100)));
          const shortName = SHORT_LABELS[dim.name] ?? dim.name;
          return (
            <div key={dim.name} className="group flex flex-col items-center text-center">
              <div className="relative flex h-36 w-7 items-end justify-center overflow-hidden rounded-full bg-[#1b2038] p-1 ring-1 ring-white/5">
                <div
                  className="w-full rounded-full transition-all duration-500"
                  style={{
                    height: `${pct}%`,
                    background:
                      "linear-gradient(180deg, #67e8f9 0%, #38bdf8 52%, #6366f1 100%)",
                    boxShadow: "0 0 16px rgba(56, 189, 248, 0.35)",
                  }}
                />
              </div>
              <span className="mt-2.5 text-xs font-medium text-slate-200">{shortName}</span>
              <span className="mt-0.5 text-[11px] tabular-nums text-slate-400">
                {dim.score} / {dim.max_score}
              </span>
            </div>
          );
        })}
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <div className="rd-inset p-4">
          <h4 className="flex items-center gap-2 text-xs font-semibold text-cyan-300">
            <span className="h-2 w-2 rounded-full bg-cyan-300" />
            Strong Evidence Factors
          </h4>
          <ul className="mt-2 space-y-1.5 text-xs text-slate-300">
            {confidence.strong_points.length ? (
              confidence.strong_points.map((pt) => <li key={pt}>• {pt}</li>)
            ) : (
              <li className="text-slate-500">None flagged.</li>
            )}
          </ul>
        </div>
        <div className="rd-inset p-4">
          <h4 className="flex items-center gap-2 text-xs font-semibold text-amber-300">
            <span className="h-2 w-2 rounded-full bg-amber-400" />
            Weaknesses &amp; Gaps
          </h4>
          <ul className="mt-2 space-y-1.5 text-xs text-slate-300">
            {confidence.weak_points.length ? (
              confidence.weak_points.map((pt) => <li key={pt}>• {pt}</li>)
            ) : (
              <li className="text-slate-500">No major gaps flagged.</li>
            )}
          </ul>
        </div>
      </div>
    </section>
  );
}
