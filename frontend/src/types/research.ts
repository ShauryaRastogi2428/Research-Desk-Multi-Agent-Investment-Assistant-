export type ClaimType = "FACT" | "CALCULATION" | "INTERPRETATION" | "THESIS";

export interface CompanyProfile {
  ticker: string;
  name: string;
  exchange: string | null;
  sector: string | null;
  industry: string | null;
  currency: string | null;
  country: string | null;
  website: string | null;
  description: string | null;
  market_cap: number | null;
  employees: number | null;
  source_name: string;
  source_url: string | null;
  retrieved_at: string;
}

export interface FinancialStatementSnapshot {
  period: string;
  revenue: number | null;
  net_income: number | null;
  gross_profit: number | null;
  operating_income: number | null;
  operating_margin: number | null;
  profit_margin: number | null;
  total_debt: number | null;
  total_cash: number | null;
  debt_to_equity: number | null;
  free_cash_flow: number | null;
  eps_trailing: number | null;
  eps_forward: number | null;
  pe_trailing: number | null;
  pe_forward: number | null;
  revenue_growth: number | null;
  currency: string | null;
}

export interface PriceBar {
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
}

export interface MarketDataBundle {
  ticker: string;
  current_price: number | null;
  previous_close: number | null;
  day_change_percent: number | null;
  fifty_two_week_high: number | null;
  fifty_two_week_low: number | null;
  market_cap: number | null;
  currency: string | null;
  financials: FinancialStatementSnapshot | null;
  annual_financials: FinancialStatementSnapshot[];
  price_history: PriceBar[];
  missing_fields: string[];
  source_name: string;
  source_url: string | null;
  retrieved_at: string;
}

export interface NewsArticleItem {
  title: string;
  url: string;
  source_name: string;
  published_at: string | null;
  summary: string | null;
  provider: string;
  retrieved_at: string;
}

export interface FilingItem {
  form_type: string;
  filing_date: string | null;
  accession_number: string;
  document_url: string;
  description: string | null;
  source_name: string;
  retrieved_at: string;
}

export interface EarningsCandidate {
  source_name: string;
  source_url: string | null;
  earnings_date: string | null;
  window_start: string | null;
  window_end: string | null;
  is_estimated: boolean | null;
  retrieved_at: string;
}

export interface PastEarningsRecord {
  earnings_date: string;
  eps_estimate: number | null;
  reported_eps: number | null;
  surprise_pct: number | null;
}

export interface EarningsCalendarData {
  ticker: string;
  next_earnings_date: string | null;
  window_start: string | null;
  window_end: string | null;
  is_estimated: boolean | null;
  eps_estimate: number | null;
  revenue_estimate: number | null;
  candidates: EarningsCandidate[];
  past_earnings: PastEarningsRecord[];
  source_name: string;
  source_url: string | null;
  retrieved_at: string;
  malformed_fields: string[];
}

export interface DataFreshnessItem {
  source_key: string;
  label: string;
  status: "fresh" | "stale" | "unavailable";
  timestamp: string | null;
  age_seconds: number | null;
  detail: string;
}

export interface CompanyDataSnapshot {
  query: string;
  profile: CompanyProfile;
  market_data: MarketDataBundle;
  news: NewsArticleItem[];
  filings: FilingItem[];
  earnings_calendar?: EarningsCalendarData | null;
  freshness?: DataFreshnessItem[];
  warnings: string[];
  retrieved_at: string;
}

export interface AgentFinding {
  id: string;
  agent_name: string;
  claim_type: ClaimType;
  statement: string;
  metric_name: string | null;
  metric_value: number | string | null;
  unit: string | null;
  source_name: string;
  source_url: string | null;
  source_date: string | null;
  confidence: number;
  evidence_ids: string[];
}

export interface FinancialAnalysisResult {
  ticker: string;
  company_name: string;
  summary: string;
  health_assessment: string;
  metrics: FinancialStatementSnapshot | null;
  findings: AgentFinding[];
  missing_data: string[];
  uncertainty_notes: string[];
}

export interface NewsEventItem {
  title: string;
  url: string;
  source_name: string;
  published_at: string | null;
  event_type: string;
  affected_area: string;
  direction: "positive" | "negative" | "neutral" | "mixed";
  importance: "high" | "medium" | "low";
  fact_summary: string;
  interpretation: string;
}

export interface NewsAnalysisResult {
  ticker: string;
  overall_sentiment: string;
  summary: string;
  events: NewsEventItem[];
  findings: AgentFinding[];
  uncertainty_notes: string[];
}

export interface TechnicalIndicators {
  as_of_date: string | null;
  latest_close: number | null;
  sma_20: number | null;
  sma_50: number | null;
  sma_200: number | null;
  rsi_14: number | null;
  macd: number | null;
  macd_signal: number | null;
  volatility_30d_annualized: number | null;
  max_drawdown_pct: number | null;
  avg_volume_20d: number | null;
  latest_volume: number | null;
  volume_ratio: number | null;
  trend_regime: string;
}

export interface TechnicalAnalysisResult {
  ticker: string;
  summary: string;
  indicators: TechnicalIndicators;
  findings: AgentFinding[];
  missing_data: string[];
  uncertainty_notes: string[];
}

export interface CompetitorComparisonItem {
  ticker: string;
  name: string;
  market_cap: number | null;
  revenue_growth: number | null;
  profit_margin: number | null;
  operating_margin: number | null;
  pe_trailing: number | null;
  source_name: string;
  source_url: string | null;
}

export interface CompetitorAnalysisResult {
  ticker: string;
  sector: string | null;
  industry: string | null;
  peers: CompetitorComparisonItem[];
  summary: string;
  findings: AgentFinding[];
  missing_data: string[];
  uncertainty_notes: string[];
}

export type EarningsStatus = "verified" | "partial" | "unavailable" | "conflicting";

export interface EarningsAnalysisResult {
  ticker: string;
  company_name: string;
  next_earnings_date: string | null;
  earnings_window_start: string | null;
  earnings_window_end: string | null;
  is_estimated: boolean | null;
  status: EarningsStatus;
  status_reason: string;
  source_name: string;
  source_url: string | null;
  retrieved_at: string | null;
  eps_estimate: number | null;
  revenue_estimate: number | null;
  candidates: EarningsCandidate[];
  past_earnings: PastEarningsRecord[];
  summary: string;
  findings: AgentFinding[];
  uncertainty_notes: string[];
}

export interface EvidenceItem {
  id: string;
  source_name: string;
  source_url: string | null;
  source_date: string | null;
  retrieved_at: string;
  evidence_type: string;
  claim_type: ClaimType;
  claim: string;
  excerpt: string | null;
  value: number | string | null;
  unit: string | null;
  reliability: number;
  agent_name: string;
  linked_finding_ids: string[];
}

export interface EvidenceSummary {
  total_items: number;
  by_evidence_type: Record<string, number>;
  by_claim_type: Record<string, number>;
  average_reliability: number;
  findings_linked_count: number;
  ungrounded_findings_count: number;
}

export interface Contradiction {
  id: string;
  contradiction_type: string;
  severity: "high" | "medium" | "low";
  status: "unresolved" | "resolved" | "partially_explained";
  title: string;
  agent_a: string;
  agent_b: string;
  claim_a: string;
  claim_b: string;
  evidence_ids: string[];
  explanation: string;
  investigation_question: string;
}

export interface DebateArgument {
  id: string;
  side: "bull" | "bear";
  rank: number;
  title: string;
  claim: string;
  evidence_ids: string[];
  assumptions: string[];
  downside_mechanism: string | null;
  risk_nature: string | null;
  strength: number;
}

export interface JudgeVerdict {
  stronger_side: "bull" | "bear" | "balanced" | "insufficient_evidence";
  summary: string;
  bull_evidence_score: number;
  bear_evidence_score: number;
  strongest_bull_ids: string[];
  strongest_bear_ids: string[];
  unsupported_or_weak_claims: string[];
  unresolved_issues: string[];
  uncertainty_preserved: string;
}

export interface RiskItem {
  id: string;
  category: string;
  severity: "high" | "medium" | "low";
  title: string;
  description: string;
  evidence_ids: string[];
  mitigant_or_watchpoint: string;
}

export interface Catalyst {
  id: string;
  category: string;
  title: string;
  description: string;
  expected_timeframe: string;
  evidence_ids: string[];
}

export interface Hypothesis {
  id: string;
  statement: string;
  supporting_evidence_ids: string[];
  opposing_evidence_ids: string[];
  verdict: "supported" | "challenged" | "inconclusive";
  unresolved_questions: string[];
}

export interface ConfidenceDimension {
  name: string;
  score: number;
  max_score: number;
  explanation: string;
}

export interface ConfidenceBreakdown {
  total_score: number;
  dimensions: ConfidenceDimension[];
  strong_points: string[];
  weak_points: string[];
  evidence_coverage_pct?: number | null;
  contradiction_count?: number;
  unresolved_contradiction_count?: number;
  disclaimer: string;
}

export interface ResearchThesis {
  company_name: string;
  ticker: string;
  research_horizon: string;
  executive_summary: string;
  fact_highlights: string[];
  calculation_highlights: string[];
  interpretation_highlights: string[];
  thesis_statement: string;
  hypotheses: Hypothesis[];
  key_evidence_ids: string[];
  open_questions: string[];
  disclaimer: string;
}

export interface AgentTaskStatus {
  agent_name: string;
  status: string;
  findings_count: number;
  error: string | null;
}

export interface CompletenessReport {
  is_complete: boolean;
  completed_agents: string[];
  failed_agents: string[];
  missing_sections: string[];
  completeness_ratio: number;
}

export interface ResearchState {
  research_run_id: string;
  user_query: string;
  company_name: string;
  ticker: string | null;
  period: string;
  status: "pending" | "running" | "completed" | "partial" | "failed";
  snapshot: CompanyDataSnapshot | null;
  financial_result: FinancialAnalysisResult | null;
  news_result: NewsAnalysisResult | null;
  technical_result: TechnicalAnalysisResult | null;
  competitor_result: CompetitorAnalysisResult | null;
  earnings_result?: EarningsAnalysisResult | null;
  data_freshness?: DataFreshnessItem[];
  evidence: EvidenceItem[];
  evidence_summary: EvidenceSummary | null;
  contradictions: Contradiction[];
  bull_arguments: DebateArgument[];
  bear_arguments: DebateArgument[];
  judge_verdict: JudgeVerdict | null;
  risks: RiskItem[];
  catalysts: Catalyst[];
  thesis: ResearchThesis | null;
  confidence: ConfidenceBreakdown | null;
  agent_statuses: Record<string, AgentTaskStatus>;
  completeness: CompletenessReport | null;
  errors: string[];
  created_at: string;
  completed_at: string | null;
}

export interface MetricDelta {
  metric_name: string;
  previous_value: number | null;
  current_value: number | null;
  delta: number | null;
  delta_pct: number | null;
  material: boolean;
  unit: string | null;
}

export interface ResearchChangeReport {
  current_run_id: string;
  previous_run_id: string | null;
  ticker: string;
  has_previous_run: boolean;
  summary: string;
  metric_deltas: MetricDelta[];
  previous_confidence_score?: number | null;
  current_confidence_score?: number | null;
  confidence_delta: number | null;
  verdict_shifted: boolean;
  previous_verdict_side: string | null;
  current_verdict_side: string | null;
  previous_evidence_count?: number | null;
  current_evidence_count?: number | null;
  previous_thesis_statement?: string | null;
  current_thesis_statement?: string | null;
  previous_run_at?: string | null;
  current_run_at?: string | null;
  new_risks: string[];
  resolved_or_dropped_risks: string[];
  new_catalysts: string[];
  new_contradictions: string[];
  new_evidence_claims: string[];
}

export interface ResearchRunSummary {
  research_run_id: string;
  ticker: string | null;
  company_name: string;
  user_query: string;
  status: string;
  confidence_score: number | null;
  stronger_side: string | null;
  created_at: string;
  completed_at: string | null;
}
