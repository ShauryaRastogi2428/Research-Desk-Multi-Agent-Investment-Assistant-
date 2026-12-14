"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  ExternalLink,
  Flag,
  Hourglass,
  Loader2,
  Search,
  ShieldAlert,
  Sparkles,
} from "lucide-react";

import { ConfidencePanel } from "@/components/ConfidencePanel";
import { ContradictionsPanel } from "@/components/ContradictionsPanel";
import { DataFreshnessBar } from "@/components/DataFreshnessBar";
import { DebatePanel } from "@/components/DebatePanel";
import { EarningsPanel } from "@/components/EarningsPanel";
import { EvidencePanel } from "@/components/EvidencePanel";
import { PriceChart } from "@/components/PriceChart";
import { ThesisAndChangesPanel } from "@/components/ThesisAndChangesPanel";
import {
  fetchCompanyHistory,
  fetchReadiness,
  fetchResearchChanges,
  startResearch,
} from "@/lib/api";
import type { ReadinessResponse } from "@/types/health";
import type {
  ResearchChangeReport,
  ResearchRunSummary,
  ResearchState,
} from "@/types/research";

type DashboardTab =
  | "overview"
  | "financials"
  | "technical"
  | "news"
  | "competitors"
  | "earnings"
  | "risks";

const DEMO_QUERY =
  "Analyse Reliance Industries for a long-term research view. Identify the strongest bull and bear arguments, major risks, recent catalysts, contradictions in the available evidence, and explain how confident the research is.";

function formatNum(val: number | null | undefined, suffix = ""): string {
  if (val === null || val === undefined) return "N/A";
  if (Math.abs(val) >= 1e12) return `${(val / 1e12).toFixed(2)}T${suffix}`;
  if (Math.abs(val) >= 1e9) return `${(val / 1e9).toFixed(2)}B${suffix}`;
  if (Math.abs(val) >= 1e6) return `${(val / 1e6).toFixed(2)}M${suffix}`;
  return `${val.toLocaleString(undefined, { maximumFractionDigits: 2 })}${suffix}`;
}

export default function HomePage() {
  const [health, setHealth] = useState<ReadinessResponse | null>(null);
  const [query, setQuery] = useState<string>("RELIANCE.NS");
  const [period, setPeriod] = useState<string>("6mo");
  const [activeTab, setActiveTab] = useState<DashboardTab>("overview");
  const [running, setRunning] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [research, setResearch] = useState<ResearchState | null>(null);
  const [changes, setChanges] = useState<ResearchChangeReport | null>(null);
  const [history, setHistory] = useState<ResearchRunSummary[]>([]);
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);

  const handleSelectEvidence = useCallback((evidenceId: string) => {
    setSelectedEvidenceId(evidenceId);
    const el = document.getElementById("evidence-explorer");
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, []);

  const loadHealth = useCallback(async () => {
    try {
      const res = await fetchReadiness();
      setHealth(res);
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    void loadHealth();
  }, [loadHealth]);

  const runAnalysis = async (targetQuery: string) => {
    const cleaned = targetQuery.trim();
    if (!cleaned) return;
    setRunning(true);
    setError(null);
    try {
      const state = await startResearch(cleaned, period);
      if (state.status === "failed") {
        setResearch(null);
        setChanges(null);
        setHistory([]);
        setError(
          state.errors.length > 0
            ? state.errors.join(" | ")
            : "Could not complete research for the requested company."
        );
        return;
      }
      setResearch(state);
      const [chg, hist] = await Promise.all([
        fetchResearchChanges(state.research_run_id).catch(() => null),
        state.ticker ? fetchCompanyHistory(state.ticker) : Promise.resolve([]),
      ]);
      setChanges(chg);
      setHistory(hist);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Research request failed");
    } finally {
      setRunning(false);
    }
  };

  const market = research?.snapshot?.market_data;
  const profile = research?.snapshot?.profile;
  const fin = research?.financial_result?.metrics;
  const tech = research?.technical_result?.indicators;

  // Progress bar metrics for the top-left reference-style card
  const totalEvidence = research?.evidence.length ?? 0;
  const totalContras = research?.contradictions.length ?? 0;
  const totalRisks = research?.risks.length ?? 0;
  const totalOpen = research?.thesis?.open_questions.length ?? 0;
  const completedAgents = research?.completeness?.completed_agents.length ?? 0;
  const totalAgents = Math.max(1, Object.keys(research?.agent_statuses ?? {}).length || 4);

  const evidencePct = Math.min(100, Math.max(12, Math.round((completedAgents / totalAgents) * 100)));
  const riskPct = Math.min(100, Math.max(10, (totalContras + totalRisks) * 10));
  const openPct = Math.min(100, Math.max(8, totalOpen * 16));

  return (
    <main className="mx-auto flex min-h-screen max-w-7xl flex-col gap-5 px-5 py-7">
      {/* Top Header & Search */}
      <header className="rd-card flex flex-col gap-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-white">
              THE RESEARCH DESK
            </h1>
            <p className="text-xs text-slate-400">
              Multi-Agent Investment Intelligence &amp; Debate Engine
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-medium ${
                health
                  ? "bg-cyan-500/10 text-cyan-300 ring-1 ring-cyan-400/25"
                  : "bg-[#1a1f36] text-slate-400 ring-1 ring-white/10"
              }`}
            >
              <Activity className="h-3.5 w-3.5" />
              {health ? `API ${health.status.toUpperCase()}` : "API Offline"}
            </span>
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void runAnalysis(query);
          }}
          className="flex flex-col gap-2.5 sm:flex-row"
        >
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search company, ticker (e.g., RELIANCE.NS, TCS, AAPL), or research question..."
              className="w-full rounded-xl border border-white/10 bg-[#0b0e1c] py-2.5 pl-10 pr-3.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-400/60 focus:outline-none"
            />
          </div>
          <select
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            aria-label="Price history period"
            className="rounded-xl border border-white/10 bg-[#0b0e1c] px-3.5 py-2.5 text-xs text-slate-200 focus:border-cyan-400/60 focus:outline-none"
          >
            <option value="1mo">1M</option>
            <option value="3mo">3M</option>
            <option value="6mo">6M</option>
            <option value="1y">1Y</option>
          </select>
          <button
            type="submit"
            disabled={running}
            className="inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-xs font-semibold text-white shadow-lg transition hover:brightness-110 disabled:opacity-50"
            style={{
              background: "linear-gradient(90deg, #4f46e5 0%, #3b82f6 55%, #06b6d4 100%)",
            }}
          >
            {running ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            {running ? "Investigating..." : "Run Research"}
          </button>
          <button
            type="button"
            disabled={running}
            onClick={() => {
              setQuery(DEMO_QUERY);
              void runAnalysis(DEMO_QUERY);
            }}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-white/10 bg-[#1a1f36] px-4 py-2.5 text-xs font-medium text-slate-200 transition hover:border-cyan-400/40 disabled:opacity-50"
          >
            <Sparkles className="h-3.5 w-3.5 text-cyan-300" />
            Demo: Reliance
          </button>
        </form>
      </header>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-950/35 p-4 text-xs text-rose-200">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {!research ? (
        <section className="grid gap-5 md:grid-cols-2">
          <div className="rd-card p-6">
            <h2 className="text-[15px] font-semibold text-white">
              Evidence-Grounded Research Workflow
            </h2>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              Enter any public ticker (such as <code>RELIANCE.NS</code>, <code>TCS</code>,{" "}
              <code>AAPL</code>, <code>MSFT</code>) or a full research question. Specialist
              LangGraph agents investigate financials, news, technicals, and peers in parallel,
              normalize evidence, surface contradictions, and adjudicate a Bull-vs-Bear debate.
            </p>
          </div>
          <div className="rd-card p-6">
            <h2 className="flex items-center gap-2 text-[15px] font-semibold text-white">
              <ShieldAlert className="h-4 w-4 text-amber-400" />
              Research &amp; Education Disclaimer
            </h2>
            <p className="mt-2 text-xs leading-relaxed text-slate-400">
              The Research Desk is an AI-assisted research and education tool. It does not
              guarantee returns and does not replace professional financial advice or the
              user&apos;s own judgment.
            </p>
          </div>
        </section>
      ) : (
        <>
          {/* Company Summary Bar */}
          <section className="rd-card flex flex-wrap items-center justify-between gap-4 p-5">
            <div>
              <div className="flex flex-wrap items-center gap-2 text-xs text-cyan-300">
                <span className="font-mono font-semibold">{research.ticker}</span>
                {profile?.exchange ? <span className="text-slate-400">· {profile.exchange}</span> : null}
                {profile?.sector ? <span className="text-slate-400">· {profile.sector}</span> : null}
              </div>
              <h2 className="mt-0.5 text-xl font-semibold text-white">
                {research.company_name || research.ticker}
              </h2>
            </div>

            <div className="flex flex-wrap gap-7 text-right">
              <div>
                <div className="text-[11px] uppercase tracking-wider text-slate-400">Price</div>
                <div className="mt-0.5 text-lg font-semibold tabular-nums text-white">
                  {market?.current_price !== null && market?.current_price !== undefined
                    ? `${market.current_price.toLocaleString()} ${market.currency ?? ""}`
                    : "N/A"}
                </div>
              </div>
              <div>
                <div className="text-[11px] uppercase tracking-wider text-slate-400">Day Change</div>
                <div
                  className={`mt-0.5 text-lg font-semibold tabular-nums ${
                    (market?.day_change_percent ?? 0) >= 0 ? "text-cyan-300" : "text-rose-400"
                  }`}
                >
                  {market?.day_change_percent !== null && market?.day_change_percent !== undefined
                    ? `${market.day_change_percent >= 0 ? "+" : ""}${market.day_change_percent.toFixed(2)}%`
                    : "N/A"}
                </div>
              </div>
              <div>
                <div className="text-[11px] uppercase tracking-wider text-slate-400">
                  Confidence
                </div>
                <div className="mt-0.5 text-lg font-semibold tabular-nums text-cyan-300">
                  {research.confidence ? `${research.confidence.total_score.toFixed(1)}/100` : "—"}
                </div>
              </div>
            </div>
          </section>

          {/* Top Bento Row: Reference-style Gradient Pill Bars + Price Trajectory */}
          <section className="grid gap-5 lg:grid-cols-12">
            <div className="rd-card flex flex-col justify-between p-6 lg:col-span-5">
              <div className="flex items-center justify-between">
                <h3 className="text-[15px] font-semibold text-white">Research Pipeline</h3>
                <span className="text-xs text-slate-400">
                  Agents: <strong className="text-slate-200">{completedAgents}/{totalAgents}</strong>
                </span>
              </div>

              <div className="mt-5 space-y-5">
                {/* Bar 1: Blue-Cyan */}
                <div className="grid grid-cols-[120px_1fr_32px] items-center gap-3">
                  <span className="flex items-center gap-2 text-xs text-slate-300">
                    <CheckCircle2 className="h-4 w-4 text-cyan-300" />
                    Evidence
                  </span>
                  <div className="h-6 rounded-full bg-[#1b2038] p-1">
                    <div
                      className="flex h-full items-center justify-between rounded-full px-1.5"
                      style={{
                        width: `${evidencePct}%`,
                        background:
                          "linear-gradient(90deg, #4f46e5 0%, #3b82f6 55%, #38bdf8 100%)",
                        boxShadow: "0 0 18px rgba(56, 189, 248, 0.35)",
                      }}
                    >
                      <span className="h-2.5 w-2.5 rounded-full border border-white/70" />
                      <span className="h-2.5 w-2.5 rounded-full bg-white shadow" />
                    </div>
                  </div>
                  <span className="text-right text-xs font-semibold tabular-nums text-slate-200">
                    {totalEvidence}
                  </span>
                </div>

                {/* Bar 2: Violet-Magenta */}
                <div className="grid grid-cols-[120px_1fr_32px] items-center gap-3">
                  <span className="flex items-center gap-2 text-xs text-slate-300">
                    <Flag className="h-4 w-4 text-fuchsia-400" />
                    Risks &amp; Conflicts
                  </span>
                  <div className="h-6 rounded-full bg-[#1b2038] p-1">
                    <div
                      className="flex h-full items-center justify-between rounded-full px-1.5"
                      style={{
                        width: `${riskPct}%`,
                        background:
                          "linear-gradient(90deg, #7c3aed 0%, #c026d3 60%, #e879f9 100%)",
                        boxShadow: "0 0 18px rgba(217, 70, 239, 0.35)",
                      }}
                    >
                      <span className="h-2.5 w-2.5 rounded-full border border-white/70" />
                      <span className="h-2.5 w-2.5 rounded-full bg-white shadow" />
                    </div>
                  </div>
                  <span className="text-right text-xs font-semibold tabular-nums text-slate-200">
                    {totalContras + totalRisks}
                  </span>
                </div>

                {/* Bar 3: Amber-Gold */}
                <div className="grid grid-cols-[120px_1fr_32px] items-center gap-3">
                  <span className="flex items-center gap-2 text-xs text-slate-300">
                    <Hourglass className="h-4 w-4 text-amber-400" />
                    Open Questions
                  </span>
                  <div className="h-6 rounded-full bg-[#1b2038] p-1">
                    <div
                      className="flex h-full items-center justify-between rounded-full px-1.5"
                      style={{
                        width: `${openPct}%`,
                        background:
                          "linear-gradient(90deg, #ea580c 0%, #f59e0b 60%, #fbbf24 100%)",
                        boxShadow: "0 0 18px rgba(245, 158, 11, 0.35)",
                      }}
                    >
                      <span className="h-2.5 w-2.5 rounded-full border border-white/70" />
                      <span className="h-2.5 w-2.5 rounded-full bg-white shadow" />
                    </div>
                  </div>
                  <span className="text-right text-xs font-semibold tabular-nums text-slate-200">
                    {totalOpen}
                  </span>
                </div>
              </div>

              <div className="mt-5 grid grid-cols-2 gap-2.5 pt-2 text-xs">
                <div className="rd-inset flex justify-between px-3 py-2">
                  <span className="text-slate-400">Market Cap</span>
                  <span className="font-medium tabular-nums text-slate-200">
                    {formatNum(market?.market_cap)}
                  </span>
                </div>
                <div className="rd-inset flex justify-between px-3 py-2">
                  <span className="text-slate-400">Trailing P/E</span>
                  <span className="font-medium tabular-nums text-slate-200">
                    {fin?.pe_trailing !== null && fin?.pe_trailing !== undefined
                      ? `${fin.pe_trailing.toFixed(2)}x`
                      : "N/A"}
                  </span>
                </div>
                <div className="rd-inset flex justify-between px-3 py-2">
                  <span className="text-slate-400">Op. Margin</span>
                  <span className="font-medium tabular-nums text-slate-200">
                    {fin?.operating_margin !== null && fin?.operating_margin !== undefined
                      ? `${(fin.operating_margin * 100).toFixed(2)}%`
                      : "N/A"}
                  </span>
                </div>
                <div className="rd-inset flex justify-between px-3 py-2">
                  <span className="text-slate-400">RSI (14)</span>
                  <span className="font-medium tabular-nums text-cyan-300">
                    {tech?.rsi_14 ?? "N/A"}
                  </span>
                </div>
              </div>
            </div>

            <div className="rd-card p-6 lg:col-span-7">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-[15px] font-semibold text-white">
                  Price Trajectory ({research.period.toUpperCase()})
                </h3>
                <div className="flex items-center gap-4 text-xs text-slate-400">
                  <span>
                    Regime:{" "}
                    <strong className="capitalize text-cyan-300">
                      {tech?.trend_regime ?? "N/A"}
                    </strong>
                  </span>
                  <span>
                    Revenue: <strong className="text-slate-200">{formatNum(fin?.revenue)}</strong>
                  </span>
                </div>
              </div>
              <PriceChart
                bars={market?.price_history ?? []}
                currency={market?.currency ?? null}
              />
            </div>
          </section>

          {/* Data Freshness Indicators */}
          <DataFreshnessBar
            items={research.data_freshness ?? research.snapshot?.freshness ?? []}
          />

          {/* Earnings Intelligence Agent */}
          <EarningsPanel earnings={research.earnings_result} />

          {/* Confidence Capsule Bars & Factor Breakdown */}
          <ConfidencePanel
            confidence={research.confidence}
            evidenceSummary={research.evidence_summary}
            contradictions={research.contradictions}
          />

          {/* Navigation Tabs for Deep-Dive Views */}
          <section className="rd-card p-6">
            <nav className="flex flex-wrap gap-1.5 border-b border-white/10 pb-4">
              {(
                [
                  ["overview", "Overview"],
                  ["financials", "Financials"],
                  ["technical", "Technical"],
                  ["news", "News"],
                  ["competitors", "Competitors"],
                  ["earnings", "Earnings"],
                  ["risks", "Risks & Catalysts"],
                ] as [DashboardTab, string][]
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setActiveTab(key)}
                  className={`rounded-full px-4 py-1.5 text-xs font-medium transition ${
                    activeTab === key
                      ? "bg-gradient-to-r from-indigo-500 to-cyan-400 text-white shadow-sm"
                      : "bg-[#1a1f36] text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {label}
                </button>
              ))}
            </nav>

            <div className="mt-4">
              {activeTab === "overview" && (
                <div className="grid gap-4 md:grid-cols-2 text-xs">
                  <div className="rd-inset p-4">
                    <h4 className="font-semibold text-cyan-300">Financial Health</h4>
                    <p className="mt-1.5 text-slate-300">
                      {research.financial_result?.summary ?? "Financial analysis unavailable."}
                    </p>
                  </div>
                  <div className="rd-inset p-4">
                    <h4 className="font-semibold text-fuchsia-300">News &amp; Market Regime</h4>
                    <p className="mt-1.5 text-slate-300">
                      {research.news_result?.summary ?? "News analysis unavailable."}
                    </p>
                  </div>
                </div>
              )}

              {activeTab === "financials" && (
                <div className="text-xs">
                  <p className="text-sm text-slate-200">
                    {research.financial_result?.summary ?? "Financial analysis unavailable."}
                  </p>
                  <p className="mt-1.5 text-slate-400">
                    {research.financial_result?.health_assessment}
                  </p>
                  {research.financial_result?.missing_data.length ? (
                    <p className="mt-2 text-amber-300">
                      Missing fields: {research.financial_result.missing_data.join(", ")}
                    </p>
                  ) : null}
                </div>
              )}

              {activeTab === "technical" && (
                <div className="text-xs">
                  <p className="text-sm text-slate-200">{research.technical_result?.summary}</p>
                  <div className="mt-4 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
                    {[
                      ["SMA 20", tech?.sma_20],
                      ["SMA 50", tech?.sma_50],
                      ["SMA 200", tech?.sma_200],
                      ["RSI 14", tech?.rsi_14],
                      ["30d Vol %", tech?.volatility_30d_annualized],
                      ["Max Drawdown %", tech?.max_drawdown_pct],
                    ].map(([label, val]) => (
                      <div key={String(label)} className="rd-inset p-3">
                        <div className="text-[11px] text-slate-400">{label}</div>
                        <div className="mt-1 text-sm font-semibold tabular-nums text-slate-100">
                          {val !== null && val !== undefined ? String(val) : "N/A"}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {activeTab === "news" && (
                <div className="space-y-2.5 text-xs">
                  {(research.news_result?.events ?? []).map((ev) => (
                    <div key={ev.url} className="rd-inset p-3.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <a
                          href={ev.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-medium text-cyan-300 hover:underline"
                        >
                          {ev.title} <ExternalLink className="h-3 w-3" />
                        </a>
                        <span className="text-[11px] text-slate-400">
                          {ev.source_name} · {ev.event_type} · {ev.direction}
                        </span>
                      </div>
                      <p className="mt-1 text-slate-400">{ev.interpretation}</p>
                    </div>
                  ))}
                </div>
              )}

              {activeTab === "competitors" && (
                <div className="text-xs">
                  <p className="text-slate-300">{research.competitor_result?.summary}</p>
                  <div className="mt-3 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-white/10 text-slate-400">
                        <tr>
                          <th className="py-2 pr-4">Ticker</th>
                          <th className="py-2 pr-4">Name</th>
                          <th className="py-2 pr-4">Market Cap</th>
                          <th className="py-2 pr-4">Op. Margin</th>
                          <th className="py-2 pr-4">P/E</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5">
                        {(research.competitor_result?.peers ?? []).map((p) => (
                          <tr key={p.ticker}>
                            <td className="py-2.5 pr-4 font-mono text-cyan-300">{p.ticker}</td>
                            <td className="py-2.5 pr-4 text-slate-200">{p.name}</td>
                            <td className="py-2.5 pr-4 tabular-nums text-slate-300">
                              {formatNum(p.market_cap)}
                            </td>
                            <td className="py-2.5 pr-4 tabular-nums text-slate-300">
                              {p.operating_margin !== null
                                ? `${(p.operating_margin * 100).toFixed(2)}%`
                                : "N/A"}
                            </td>
                            <td className="py-2.5 pr-4 tabular-nums text-slate-300">
                              {p.pe_trailing !== null ? `${p.pe_trailing.toFixed(2)}x` : "N/A"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {activeTab === "earnings" && (
                <div className="text-xs space-y-2">
                  <p className="text-sm text-slate-200">
                    {research.earnings_result?.summary ?? "Earnings intelligence unavailable."}
                  </p>
                  <p className="text-slate-400">
                    Status: <strong className="text-cyan-300">{research.earnings_result?.status ?? "unavailable"}</strong>
                    {research.earnings_result?.status_reason
                      ? ` — ${research.earnings_result.status_reason}`
                      : ""}
                  </p>
                </div>
              )}

              {activeTab === "risks" && (
                <div className="grid gap-4 md:grid-cols-2 text-xs">
                  <div className="space-y-2.5">
                    <h4 className="font-semibold text-rose-300">
                      Risks ({research.risks.length})
                    </h4>
                    {research.risks.map((r) => (
                      <div key={r.id} className="rd-inset p-3.5">
                        <div className="font-medium text-slate-100">
                          [{r.severity.toUpperCase()} · {r.category}] {r.title}
                        </div>
                        <p className="mt-1 text-slate-400">{r.description}</p>
                      </div>
                    ))}
                  </div>
                  <div className="space-y-2.5">
                    <h4 className="font-semibold text-cyan-300">
                      Catalysts ({research.catalysts.length})
                    </h4>
                    {research.catalysts.length ? (
                      research.catalysts.map((c) => (
                        <div key={c.id} className="rd-inset p-3.5">
                          <div className="font-medium text-slate-100">
                            [{c.category}] {c.title}
                          </div>
                          <p className="mt-1 text-slate-400">{c.description}</p>
                        </div>
                      ))
                    ) : (
                      <p className="text-slate-400">No explicit catalysts extracted.</p>
                    )}
                  </div>
                </div>
              )}
            </div>
          </section>

          <DebatePanel
            bullArguments={research.bull_arguments}
            bearArguments={research.bear_arguments}
            judgeVerdict={research.judge_verdict}
            onSelectEvidence={handleSelectEvidence}
          />
          <ContradictionsPanel
            contradictions={research.contradictions}
            onSelectEvidence={handleSelectEvidence}
          />
          <EvidencePanel
            evidence={research.evidence}
            selectedEvidenceId={selectedEvidenceId}
          />
          <ThesisAndChangesPanel
            thesis={research.thesis}
            changes={changes}
            history={history}
            onSelectEvidence={handleSelectEvidence}
          />
        </>
      )}
    </main>
  );
}
