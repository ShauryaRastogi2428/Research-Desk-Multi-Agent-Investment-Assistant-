"use client";

import { useState } from "react";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  ExternalLink,
  HelpCircle,
} from "lucide-react";

import type { EarningsAnalysisResult, EarningsStatus } from "@/types/research";

interface EarningsPanelProps {
  earnings: EarningsAnalysisResult | null | undefined;
}

const STATUS_STYLES: Record<
  EarningsStatus,
  { badge: string; label: string }
> = {
  verified: {
    badge: "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-400/30",
    label: "Verified",
  },
  partial: {
    badge: "bg-amber-500/15 text-amber-300 ring-1 ring-amber-400/30",
    label: "Partial / Estimated",
  },
  conflicting: {
    badge: "bg-rose-500/15 text-rose-300 ring-1 ring-rose-400/30",
    label: "Conflicting",
  },
  unavailable: {
    badge: "bg-slate-700/40 text-slate-300 ring-1 ring-white/10",
    label: "Unavailable",
  },
};

function formatDate(iso: string | null | undefined): string {
  if (!iso) return "Unavailable";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "Unavailable";
  return parsed.toISOString().slice(0, 10);
}

function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) return "Timestamp unavailable";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "Timestamp unavailable";
  return `${parsed.toISOString().slice(0, 19).replace("T", " ")}Z`;
}

export function EarningsPanel({ earnings }: EarningsPanelProps) {
  const [expanded, setExpanded] = useState(false);

  if (!earnings) {
    return (
      <section className="rd-card p-6 text-xs text-slate-400">
        <div className="flex items-center gap-2 text-[15px] font-semibold text-white">
          <Calendar className="h-4 w-4 text-cyan-300" />
          Earnings Intelligence
        </div>
        <p className="mt-2">Earnings intelligence data was not returned for this run.</p>
      </section>
    );
  }

  const style = STATUS_STYLES[earnings.status] ?? STATUS_STYLES.unavailable;
  const StatusIcon =
    earnings.status === "verified"
      ? CheckCircle2
      : earnings.status === "conflicting" || earnings.status === "partial"
        ? AlertTriangle
        : HelpCircle;

  return (
    <section className="rd-card p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <Calendar className="h-4 w-4 text-cyan-300" />
          <h3 className="text-[15px] font-semibold text-white">Earnings Intelligence</h3>
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${style.badge}`}
          >
            <StatusIcon className="h-3 w-3" />
            {style.label}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1">
            <Clock className="h-3 w-3 text-slate-400" />
            Retrieved: {formatTimestamp(earnings.retrieved_at)}
          </span>
          {earnings.source_url ? (
            <a
              href={earnings.source_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-cyan-300 hover:underline"
            >
              {earnings.source_name} <ExternalLink className="h-3 w-3" />
            </a>
          ) : (
            <span>Source: {earnings.source_name}</span>
          )}
        </div>
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rd-inset p-3.5">
          <div className="text-[11px] text-slate-400">Next Known Earnings Date</div>
          <div className="mt-1 text-base font-semibold tabular-nums text-white">
            {formatDate(earnings.next_earnings_date)}
          </div>
          <div className="mt-0.5 text-[11px] text-slate-400">
            {earnings.is_estimated === true
              ? "Marked as estimate"
              : earnings.is_estimated === false
                ? "Confirmed by source"
                : "Confirmation flag not provided"}
          </div>
        </div>

        <div className="rd-inset p-3.5">
          <div className="text-[11px] text-slate-400">Reporting Window</div>
          <div className="mt-1 text-sm font-medium tabular-nums text-slate-100">
            {earnings.earnings_window_start || earnings.earnings_window_end
              ? `${formatDate(earnings.earnings_window_start)} → ${formatDate(earnings.earnings_window_end)}`
              : "Unavailable"}
          </div>
          <div className="mt-0.5 text-[11px] text-slate-400">
            {earnings.candidates.length} source signal(s) checked
          </div>
        </div>

        <div className="rd-inset p-3.5">
          <div className="text-[11px] text-slate-400">Consensus EPS Estimate</div>
          <div className="mt-1 text-base font-semibold tabular-nums text-cyan-300">
            {earnings.eps_estimate !== null ? earnings.eps_estimate.toFixed(2) : "N/A"}
          </div>
          <div className="mt-0.5 text-[11px] text-slate-400">Provider forward estimate</div>
        </div>

        <div className="rd-inset p-3.5">
          <div className="text-[11px] text-slate-400">Source &amp; Status</div>
          <div className="mt-1 truncate text-xs font-medium text-slate-200">
            {earnings.source_name}
          </div>
          <div className="mt-0.5 text-[11px] text-slate-400 line-clamp-2">
            {earnings.status_reason || earnings.summary}
          </div>
        </div>
      </div>

      <p className="mt-3 text-xs text-slate-300">{earnings.summary}</p>

      {earnings.uncertainty_notes.length > 0 && (
        <ul className="mt-2 space-y-1 text-[11px] text-amber-300/90">
          {earnings.uncertainty_notes.map((note) => (
            <li key={note}>• {note}</li>
          ))}
        </ul>
      )}

      {(earnings.candidates.length > 0 || earnings.past_earnings.length > 0) && (
        <div className="mt-3">
          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-[#1a1f36] px-3 py-1.5 text-[11px] font-medium text-slate-200 transition hover:border-cyan-400/40"
          >
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
            {expanded
              ? "Hide Source Signals & Past Earnings"
              : `Inspect Source Signals (${earnings.candidates.length}) & Past Earnings (${earnings.past_earnings.length})`}
          </button>

          {expanded && (
            <div className="mt-3 grid gap-4 md:grid-cols-2 text-xs">
              <div className="rd-inset p-3.5">
                <h4 className="font-semibold text-cyan-300">Provider Date Signals</h4>
                {earnings.candidates.length === 0 ? (
                  <p className="mt-1.5 text-slate-400">No upcoming date signals returned.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {earnings.candidates.map((cand, idx) => (
                      <li
                        key={`${cand.source_name}-${idx}`}
                        className="border-b border-white/5 pb-2 last:border-0 last:pb-0"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-slate-200">{cand.source_name}</span>
                          <span className="font-mono text-cyan-300">
                            {formatDate(cand.earnings_date)}
                          </span>
                        </div>
                        <div className="mt-0.5 text-[11px] text-slate-400">
                          Retrieved: {formatTimestamp(cand.retrieved_at)}
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="rd-inset p-3.5">
                <h4 className="font-semibold text-fuchsia-300">Recent Reported Earnings</h4>
                {earnings.past_earnings.length === 0 ? (
                  <p className="mt-1.5 text-slate-400">No historical earnings rows returned.</p>
                ) : (
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full text-left text-[11px]">
                      <thead className="border-b border-white/10 text-slate-400">
                        <tr>
                          <th className="py-1 pr-2">Date</th>
                          <th className="py-1 pr-2">Est. EPS</th>
                          <th className="py-1 pr-2">Reported</th>
                          <th className="py-1">Surprise</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5">
                        {earnings.past_earnings.map((row) => (
                          <tr key={row.earnings_date}>
                            <td className="py-1.5 pr-2 font-mono text-slate-200">
                              {formatDate(row.earnings_date)}
                            </td>
                            <td className="py-1.5 pr-2 tabular-nums text-slate-300">
                              {row.eps_estimate !== null ? row.eps_estimate.toFixed(2) : "N/A"}
                            </td>
                            <td className="py-1.5 pr-2 tabular-nums text-slate-200">
                              {row.reported_eps !== null ? row.reported_eps.toFixed(2) : "N/A"}
                            </td>
                            <td
                              className={`py-1.5 tabular-nums ${
                                (row.surprise_pct ?? 0) >= 0 ? "text-emerald-300" : "text-rose-300"
                              }`}
                            >
                              {row.surprise_pct !== null
                                ? `${row.surprise_pct >= 0 ? "+" : ""}${row.surprise_pct.toFixed(2)}%`
                                : "N/A"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
