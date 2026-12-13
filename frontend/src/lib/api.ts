import type { ReadinessResponse } from "@/types/health";
import type {
  ResearchChangeReport,
  ResearchRunSummary,
  ResearchState,
} from "@/types/research";

export function getApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
}

export async function fetchReadiness(): Promise<ReadinessResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/health`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`Backend health request failed with status ${response.status}`);
  }
  return (await response.json()) as ReadinessResponse;
}

export async function startResearch(
  query: string,
  period: string = "6mo",
  ticker?: string
): Promise<ResearchState> {
  const response = await fetch(`${getApiBaseUrl()}/api/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query,
      period,
      ticker: ticker?.trim() || null,
      async_mode: false,
    }),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Research request failed (${response.status}): ${detail}`);
  }
  return (await response.json()) as ResearchState;
}

export async function fetchResearchChanges(runId: string): Promise<ResearchChangeReport> {
  const response = await fetch(`${getApiBaseUrl()}/api/research/${runId}/changes`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`Changes lookup failed (${response.status})`);
  }
  return (await response.json()) as ResearchChangeReport;
}

export async function fetchCompanyHistory(ticker: string): Promise<ResearchRunSummary[]> {
  const response = await fetch(
    `${getApiBaseUrl()}/api/company/${encodeURIComponent(ticker)}/history`,
    { cache: "no-store" }
  );
  if (!response.ok) {
    return [];
  }
  return (await response.json()) as ResearchRunSummary[];
}
