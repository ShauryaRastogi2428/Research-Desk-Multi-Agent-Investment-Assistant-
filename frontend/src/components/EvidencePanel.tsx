"use client";

import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Clock,
  ExternalLink,
  Eye,
  EyeOff,
  FileCheck2,
  Search,
  ShieldAlert,
} from "lucide-react";

import type { EvidenceItem } from "@/types/research";

interface EvidencePanelProps {
  evidence: EvidenceItem[];
  selectedEvidenceId?: string | null;
}

function getVerificationStatus(ev: EvidenceItem): {
  label: string;
  badgeClass: string;
  verified: boolean;
} {
  if (ev.source_url && (ev.evidence_type === "filing" || ev.reliability >= 0.85)) {
    return {
      label: "Verified Source",
      badgeClass: "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-400/30",
      verified: true,
    };
  }
  if (ev.source_url || ev.source_date) {
    return {
      label: "Partially Verified",
      badgeClass: "bg-cyan-500/15 text-cyan-300 ring-1 ring-cyan-400/30",
      verified: false,
    };
  }
  return {
    label: "Unverified / Undated",
    badgeClass: "bg-amber-500/15 text-amber-300 ring-1 ring-amber-400/30",
    verified: false,
  };
}

function formatTs(iso: string | null | undefined): string {
  if (!iso) return "Unavailable";
  return `${iso.slice(0, 19).replace("T", " ")}Z`;
}

export function EvidencePanel({ evidence, selectedEvidenceId }: EvidencePanelProps) {
  const [filterType, setFilterType] = useState<string>("ALL");
  const [searchTerm, setSearchTerm] = useState<string>("");
  const [expandedIds, setExpandedIds] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!selectedEvidenceId) return;
    setFilterType("ALL");
    setSearchTerm("");
    setExpandedIds((prev) => ({ ...prev, [selectedEvidenceId]: true }));
  }, [selectedEvidenceId]);

  const toggleExpand = (id: string) => {
    setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const normalizedSearch = searchTerm.trim().toLowerCase();
  const filtered = evidence.filter((ev) => {
    if (filterType !== "ALL" && ev.claim_type !== filterType) {
      return false;
    }
    if (!normalizedSearch) return true;
    return (
      ev.id.toLowerCase().includes(normalizedSearch) ||
      ev.claim.toLowerCase().includes(normalizedSearch) ||
      ev.source_name.toLowerCase().includes(normalizedSearch) ||
      ev.agent_name.toLowerCase().includes(normalizedSearch)
    );
  });

  return (
    <section id="evidence-explorer" className="rd-card p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="flex items-center gap-2 text-[15px] font-semibold text-white">
          <FileCheck2 className="h-4 w-4 text-cyan-300" />
          Evidence Explorer
          <span className="text-xs font-normal text-slate-400">
            ({filtered.length} / {evidence.length})
          </span>
        </h3>
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Filter ID, claim, source..."
              className="rounded-full border border-white/10 bg-[#0e1120] py-1 pl-8 pr-3 text-[11px] text-slate-200 placeholder:text-slate-500 focus:border-cyan-400/50 focus:outline-none"
            />
          </div>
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
      </div>

      {filtered.length === 0 ? (
        <p className="mt-4 text-xs text-slate-400">
          No matching evidence records found for the current filter.
        </p>
      ) : (
        <div className="mt-4 max-h-[28rem] space-y-2.5 overflow-y-auto pr-1">
          {filtered.map((ev) => {
            const isExpanded = Boolean(expandedIds[ev.id]);
            const isHighlighted = selectedEvidenceId === ev.id;
            const verification = getVerificationStatus(ev);

            return (
              <div
                key={ev.id}
                className={`rd-inset p-3.5 text-xs transition ${
                  isHighlighted ? "ring-1 ring-cyan-400/60" : ""
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-md bg-[#1d223b] px-2 py-0.5 font-mono text-[11px] text-cyan-300">
                      {ev.id}
                    </span>
                    <span className="rounded-full bg-indigo-500/15 px-2 py-0.5 text-[10px] font-semibold text-indigo-300">
                      {ev.claim_type}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-medium ${verification.badgeClass}`}
                    >
                      {verification.verified ? (
                        <CheckCircle2 className="h-3 w-3" />
                      ) : (
                        <ShieldAlert className="h-3 w-3" />
                      )}
                      {verification.label}
                    </span>
                    <span className="text-[11px] text-slate-400">{ev.evidence_type}</span>
                  </div>

                  <div className="flex items-center gap-2.5">
                    <span className="text-[11px] tabular-nums text-slate-400">
                      Reliability {(ev.reliability * 100).toFixed(0)}%
                    </span>
                    <button
                      type="button"
                      onClick={() => toggleExpand(ev.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-[#1a1f36] px-2.5 py-1 text-[11px] font-medium text-cyan-300 transition hover:border-cyan-400/40"
                    >
                      {isExpanded ? (
                        <>
                          <EyeOff className="h-3 w-3" /> Hide Evidence
                        </>
                      ) : (
                        <>
                          <Eye className="h-3 w-3" /> View Evidence
                        </>
                      )}
                    </button>
                  </div>
                </div>

                <p className="mt-2 text-slate-200">{ev.claim}</p>

                <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
                  <span>Source: {ev.source_name}</span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    Retrieved: {formatTs(ev.retrieved_at)}
                  </span>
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

                {isExpanded && (
                  <div className="mt-3 rounded-lg border border-white/10 bg-[#0b0e1c] p-3 text-[11px] text-slate-300 space-y-1.5">
                    <div className="grid gap-2 sm:grid-cols-2">
                      <div>
                        <span className="text-slate-400">Evidence ID:</span>{" "}
                        <span className="font-mono text-cyan-300">{ev.id}</span>
                      </div>
                      <div>
                        <span className="text-slate-400">Agent:</span> {ev.agent_name}
                      </div>
                      <div>
                        <span className="text-slate-400">Source Date:</span>{" "}
                        {ev.source_date ? formatTs(ev.source_date) : "Undated"}
                      </div>
                      <div>
                        <span className="text-slate-400">Retrieved At:</span>{" "}
                        {formatTs(ev.retrieved_at)}
                      </div>
                      {ev.value !== null && ev.value !== undefined && (
                        <div>
                          <span className="text-slate-400">Measured Value:</span>{" "}
                          <span className="font-mono text-slate-100">
                            {String(ev.value)} {ev.unit ?? ""}
                          </span>
                        </div>
                      )}
                      <div>
                        <span className="text-slate-400">Linked Findings:</span>{" "}
                        {ev.linked_finding_ids.length > 0
                          ? ev.linked_finding_ids.join(", ")
                          : "Direct source record"}
                      </div>
                    </div>
                    {ev.excerpt && (
                      <div className="pt-1 text-slate-400">
                        <span className="font-medium text-slate-300">Excerpt:</span> {ev.excerpt}
                      </div>
                    )}
                    <div className="pt-1">
                      <span className="text-slate-400">Source URL:</span>{" "}
                      {ev.source_url ? (
                        <a
                          href={ev.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="break-all text-cyan-300 hover:underline"
                        >
                          {ev.source_url}
                        </a>
                      ) : (
                        <span className="text-slate-500">No URL provided by source</span>
                      )}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
