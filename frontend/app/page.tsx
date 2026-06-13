"use client";

import { useState, useEffect, useCallback, useRef } from "react";

// ─── Types ────────────────────────────────────────────────────────────────────

type ResearchScope = "financials" | "patents" | "news" | "competitors";
type JobStatus = "running" | "completed" | "failed" | "max_turns_exceeded";

interface Citation {
  source: string;
  url: string | null;
  excerpt: string;
  agent_name: string;
}

interface JobResponse {
  job_id: string;
  status: JobStatus;
  final_report: string | null;
  citations: Citation[];
  estimated_cost_usd: number;
  latency_ms: number;
  error: string | null;
}

// ─── Config ───────────────────────────────────────────────────────────────────

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const SCOPE_META: Record<ResearchScope, { label: string; desc: string; color: string }> = {
  competitors: { label: "Competitors", desc: "Web search · market positioning", color: "#22d3ee" },
  news:        { label: "Sentiment",   desc: "News · analyst opinion",          color: "#4ade80" },
  financials:  { label: "Financials",  desc: "SEC EDGAR · 10-K / 10-Q",        color: "#fbbf24" },
  patents:     { label: "Patents",     desc: "USPTO · IP portfolio",            color: "#a78bfa" },
};

const AGENT_STEPS: { key: string; label: string; color: string; scope?: ResearchScope }[] = [
  { key: "supervisor",         label: "Supervisor",        color: "#fb923c" },
  { key: "web_researcher",     label: "Web Researcher",    color: "#22d3ee", scope: "competitors" },
  { key: "sec_analyst",        label: "SEC Analyst",       color: "#fbbf24", scope: "financials"  },
  { key: "patent_scout",       label: "Patent Scout",      color: "#a78bfa", scope: "patents"     },
  { key: "sentiment_analyst",  label: "Sentiment Analyst", color: "#4ade80", scope: "news"        },
  { key: "guardrails",         label: "Guardrails",        color: "#f472b6" },
  { key: "report_synthesizer", label: "Synthesizer",       color: "#fb923c" },
];

// ─── Micro-components ─────────────────────────────────────────────────────────

function Tag({ children, color = "#22d3ee" }: { children: React.ReactNode; color?: string }) {
  return (
    <span
      className="mono text-[10px] px-2 py-0.5 rounded-sm border font-medium"
      style={{ color, borderColor: color + "44", backgroundColor: color + "10" }}
    >
      {children}
    </span>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-3 mb-6">
      <span className="text-[10px] mono uppercase tracking-[0.2em] text-[#444] shrink-0">{children}</span>
      <span className="flex-1 h-px bg-[#1a1a1a]" />
    </div>
  );
}

function KpiCard({ label, value, sub, color = "#efefef" }: {
  label: string; value: string; sub?: string; color?: string;
}) {
  return (
    <div className="bg-[#0f0f0f] border border-[#1e1e1e] rounded-lg p-4">
      <p className="text-[10px] uppercase tracking-widest text-[#444] mono mb-2">{label}</p>
      <p className="text-xl font-semibold mono" style={{ color }}>{value}</p>
      {sub && <p className="text-[11px] text-[#555] mt-1">{sub}</p>}
    </div>
  );
}

// ─── Markdown renderer ────────────────────────────────────────────────────────

function renderInline(text: string): React.ReactNode {
  const segments = text.split(/(\*\*[^*]+\*\*|\[\d+\])/g);
  return segments.map((seg, idx) => {
    if (seg.startsWith("**") && seg.endsWith("**")) {
      return <strong key={idx} className="text-[#ddd] font-semibold">{seg.slice(2, -2)}</strong>;
    }
    if (/^\[\d+\]$/.test(seg)) {
      return <sup key={idx} className="mono text-[#22d3ee] text-[10px] ml-0.5">{seg}</sup>;
    }
    return <span key={idx}>{seg}</span>;
  });
}

function MarkdownReport({ content }: { content: string }) {
  const lines = content.split("\n");
  const elements: React.ReactNode[] = [];
  let listBuf: React.ReactNode[] = [];
  let listKey = 0;

  function flushList() {
    if (listBuf.length === 0) return;
    elements.push(
      <ul key={`ul-${listKey++}`} className="space-y-2 mb-4">
        {listBuf.map((item, i) => <li key={i}>{item}</li>)}
      </ul>
    );
    listBuf = [];
  }

  lines.forEach((line, idx) => {
    const t = line.trim();
    const key = `ln-${idx}`;

    if (t.startsWith("# ") && !t.startsWith("## ")) {
      flushList();
      elements.push(
        <h1 key={key} className="text-2xl font-bold text-[#efefef] mb-4 mt-2">
          {renderInline(t.slice(2))}
        </h1>
      );
    } else if (t.startsWith("## ")) {
      flushList();
      elements.push(
        <h2 key={key} className="text-base font-semibold text-[#22d3ee] mt-8 mb-3 pb-2 border-b border-[#1a1a1a]">
          {renderInline(t.slice(3))}
        </h2>
      );
    } else if (t.startsWith("### ")) {
      flushList();
      elements.push(
        <h3 key={key} className="text-sm font-semibold text-[#ccc] mt-4 mb-2">
          {renderInline(t.slice(4))}
        </h3>
      );
    } else if (t.startsWith("- ") || t.startsWith("* ")) {
      listBuf.push(
        <span className="flex gap-2 text-[13px] text-[#888] leading-relaxed">
          <span className="text-[#444] shrink-0 mt-[2px]">▸</span>
          <span>{renderInline(t.slice(2))}</span>
        </span>
      );
    } else if (/^\d+\.\s/.test(t)) {
      const m = t.match(/^(\d+)\.\s(.*)/);
      if (m) {
        listBuf.push(
          <span className="flex gap-3 text-[13px] text-[#888] leading-relaxed">
            <span className="mono text-[#555] shrink-0 text-[11px] mt-[2px]">{m[1]}.</span>
            <span>{renderInline(m[2])}</span>
          </span>
        );
      }
    } else if (t === "---") {
      flushList();
      elements.push(<hr key={key} className="border-[#1a1a1a] my-6" />);
    } else if (t === "") {
      flushList();
    } else if (t.startsWith("*Prepared") || t.startsWith("*Date")) {
      flushList();
      elements.push(
        <p key={key} className="text-[11px] text-[#333] italic mt-4">
          {t.replace(/\*/g, "")}
        </p>
      );
    } else {
      flushList();
      elements.push(
        <p key={key} className="text-[13px] text-[#888] leading-relaxed mb-3">
          {renderInline(t)}
        </p>
      );
    }
  });

  flushList();
  return <div>{elements}</div>;
}

// ─── Main page ────────────────────────────────────────────────────────────────

export default function Page() {
  const [company, setCompany] = useState("");
  const [query, setQuery]     = useState("");
  const [scope, setScope]     = useState<ResearchScope[]>(["competitors", "news"]);
  const [job, setJob]         = useState<JobResponse | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [copied, setCopied]   = useState(false);
  const [phase, setPhase]     = useState<"idle" | "submitting" | "running" | "done">("idle");
  const [error, setError]     = useState<string | null>(null);

  const pollRef  = useRef<ReturnType<typeof setInterval> | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = useCallback(() => {
    if (pollRef.current)  clearInterval(pollRef.current);
    if (timerRef.current) clearInterval(timerRef.current);
  }, []);

  useEffect(() => () => stopPolling(), [stopPolling]);

  const toggleScope = (s: ResearchScope) =>
    setScope(prev => prev.includes(s) ? prev.filter(x => x !== s) : [...prev, s]);

  const poll = useCallback(async (id: string) => {
    try {
      const res = await fetch(`${API_URL}/research/${id}`);
      if (!res.ok) return;
      const data: JobResponse = await res.json();
      setJob(data);
      if (data.status !== "running") {
        stopPolling();
        setPhase("done");
      }
    } catch { /* retry next tick */ }
  }, [stopPolling]);

  const submit = async () => {
    if (!company.trim() || scope.length === 0) return;
    setError(null);
    setPhase("submitting");
    setElapsed(0);
    setJob(null);

    const effectiveQuery =
      query.trim() || `Analyze ${company.trim()} competitive position and market strategy`;

    try {
      const res = await fetch(`${API_URL}/research/run`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: effectiveQuery,
          target_company: company.trim(),
          research_scope: scope,
        }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({})) as { detail?: string };
        throw new Error(err.detail ?? `HTTP ${res.status}`);
      }

      const data: JobResponse = await res.json();
      setPhase("running");
      timerRef.current = setInterval(() => setElapsed(e => e + 1), 1000);
      pollRef.current  = setInterval(() => poll(data.job_id), 2000);
      poll(data.job_id);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Request failed";
      setError(msg);
      setPhase("idle");
    }
  };

  const reset = () => {
    stopPolling();
    setPhase("idle");
    setJob(null);
    setElapsed(0);
    setError(null);
  };

  const copyReport = async () => {
    if (!job?.final_report) return;
    await navigator.clipboard.writeText(job.final_report);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const fmtElapsed = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  const fmtMs = (ms: number) => ms >= 60000 ? `${(ms / 60000).toFixed(1)}m` : `${(ms / 1000).toFixed(1)}s`;

  const visibleSteps = AGENT_STEPS.filter(s => !s.scope || scope.includes(s.scope));

  return (
    <div className="min-h-screen bg-[#080808] text-[#efefef]">

      {/* ── NAV ── */}
      <nav className="sticky top-0 z-50 border-b border-[#161616] bg-[#080808]/96 backdrop-blur-sm">
        <div className="max-w-5xl mx-auto px-4 h-12 flex items-center justify-between">
          <button
            onClick={reset}
            className="mono text-[#22d3ee] font-bold text-sm tracking-tight hover:opacity-70 transition-opacity"
          >
            MARKET_INTEL
          </button>
          <div className="hidden sm:flex items-center gap-2">
            {(Object.entries(SCOPE_META) as [ResearchScope, typeof SCOPE_META[ResearchScope]][]).map(([k, m]) => (
              <Tag key={k} color={m.color}>{m.label}</Tag>
            ))}
          </div>
        </div>
      </nav>

      <div className="max-w-5xl mx-auto px-4 py-12">

        {/* ═══ IDLE ═══ */}
        {phase === "idle" && (
          <div className="fade-up max-w-2xl mx-auto">

            <div className="mb-10 text-center">
              <div className="flex justify-center gap-2 mb-5 flex-wrap">
                {(["Multi-Agent", "LangGraph", "Nemotron", "Tavily · SEC · Patents"] as const).map((t, i) => (
                  <Tag key={t} color={["#22d3ee", "#4ade80", "#a78bfa", "#fbbf24"][i]}>{t}</Tag>
                ))}
              </div>
              <h1 className="text-3xl font-bold tracking-tight mb-3">Market Intelligence Research</h1>
              <p className="text-[#555] text-sm leading-relaxed max-w-lg mx-auto">
                Enter a company to generate an analyst-grade competitive intelligence report using
                a squad of specialized AI research agents.
              </p>
            </div>

            {error && (
              <div className="mb-4 p-3 bg-[#f87171]/10 border border-[#f87171]/30 rounded-lg">
                <p className="text-[#f87171] text-sm mono">{error}</p>
              </div>
            )}

            <div className="bg-[#0f0f0f] border border-[#1e1e1e] rounded-xl p-6 space-y-5">

              <div>
                <label className="block text-[10px] mono uppercase tracking-widest text-[#444] mb-2">
                  Company Name <span className="text-[#f87171]">*</span>
                </label>
                <input
                  type="text"
                  value={company}
                  onChange={e => setCompany(e.target.value)}
                  onKeyDown={e => e.key === "Enter" && submit()}
                  placeholder="e.g. Salesforce, OpenAI, NVIDIA…"
                  className="w-full bg-[#0a0a0a] border border-[#1e1e1e] rounded-lg px-4 py-3 text-[#ddd] text-sm mono placeholder-[#333] focus:outline-none focus:border-[#22d3ee]/50 transition-colors"
                />
              </div>

              <div>
                <label className="block text-[10px] mono uppercase tracking-widest text-[#444] mb-2">
                  Research Query <span className="text-[#333]">(optional)</span>
                </label>
                <input
                  type="text"
                  value={query}
                  onChange={e => setQuery(e.target.value)}
                  onKeyDown={e => e.key === "Enter" && submit()}
                  placeholder={company ? `Analyze ${company} competitive position…` : "Custom research question…"}
                  className="w-full bg-[#0a0a0a] border border-[#1e1e1e] rounded-lg px-4 py-3 text-[#ddd] text-sm mono placeholder-[#333] focus:outline-none focus:border-[#22d3ee]/50 transition-colors"
                />
              </div>

              <div>
                <label className="block text-[10px] mono uppercase tracking-widest text-[#444] mb-3">
                  Research Scope
                </label>
                <div className="grid grid-cols-2 gap-2">
                  {(Object.entries(SCOPE_META) as [ResearchScope, typeof SCOPE_META[ResearchScope]][]).map(([key, meta]) => {
                    const active = scope.includes(key);
                    return (
                      <button
                        key={key}
                        onClick={() => toggleScope(key)}
                        className="p-3 rounded-lg border text-left transition-all"
                        style={
                          active
                            ? { borderColor: meta.color + "55", backgroundColor: meta.color + "0d" }
                            : { borderColor: "#1e1e1e", backgroundColor: "transparent" }
                        }
                      >
                        <div className="flex items-center justify-between mb-1">
                          <span
                            className="mono text-[11px] font-semibold"
                            style={{ color: active ? meta.color : "#555" }}
                          >
                            {meta.label}
                          </span>
                          <span
                            className="w-4 h-4 rounded border flex items-center justify-center text-[9px] font-bold"
                            style={
                              active
                                ? { borderColor: meta.color, backgroundColor: meta.color, color: "#080808" }
                                : { borderColor: "#2a2a2a", color: "transparent" }
                            }
                          >
                            ✓
                          </span>
                        </div>
                        <p className="text-[10px] text-[#444] mono">{meta.desc}</p>
                      </button>
                    );
                  })}
                </div>
              </div>

              <button
                onClick={submit}
                disabled={!company.trim() || scope.length === 0}
                className="w-full py-3 rounded-lg mono text-sm font-semibold transition-all disabled:opacity-25 disabled:cursor-not-allowed"
                style={{
                  borderWidth: 1,
                  borderStyle: "solid",
                  borderColor: company.trim() && scope.length > 0 ? "#22d3ee55" : "#1e1e1e",
                  backgroundColor: company.trim() && scope.length > 0 ? "#22d3ee12" : "transparent",
                  color: company.trim() && scope.length > 0 ? "#22d3ee" : "#333",
                }}
              >
                ANALYZE →
              </button>
            </div>
          </div>
        )}

        {/* ═══ SUBMITTING ═══ */}
        {phase === "submitting" && (
          <div className="fade-up max-w-2xl mx-auto text-center py-24">
            <div className="w-8 h-8 border-2 border-[#22d3ee]/20 border-t-[#22d3ee] rounded-full animate-spin mx-auto mb-5" />
            <p className="mono text-[#444] text-sm">Submitting request…</p>
          </div>
        )}

        {/* ═══ RUNNING ═══ */}
        {phase === "running" && (
          <div className="fade-up max-w-2xl mx-auto">
            <div className="text-center mb-10">
              <p className="text-[10px] mono uppercase tracking-[0.2em] text-[#444] mb-2">Analyzing</p>
              <h2 className="text-2xl font-bold text-[#efefef] mb-2">{company}</h2>
              <p className="mono text-[#22d3ee] text-sm tabular-nums">{fmtElapsed(elapsed)}</p>
            </div>

            <div className="bg-[#0f0f0f] border border-[#1e1e1e] rounded-xl p-6">
              <SectionLabel>Agent Pipeline</SectionLabel>
              <div className="space-y-4">
                {visibleSteps.map(step => (
                  <div key={step.key} className="flex items-center gap-3">
                    <div
                      className="w-5 h-5 rounded-full border flex items-center justify-center shrink-0"
                      style={{ borderColor: step.color + "44", backgroundColor: step.color + "0d" }}
                    >
                      <div
                        className="w-1.5 h-1.5 rounded-full animate-pulse"
                        style={{ backgroundColor: step.color }}
                      />
                    </div>
                    <span className="text-sm text-[#666]">{step.label}</span>
                    <span className="flex-1 h-px bg-[#161616]" />
                    <span className="mono text-[10px] text-[#2a2a2a]">running…</span>
                  </div>
                ))}
              </div>
              <p className="text-[11px] text-[#333] mono mt-6 text-center">
                Typical completion: 90 – 180 seconds
              </p>
            </div>
          </div>
        )}

        {/* ═══ DONE ═══ */}
        {phase === "done" && job && (
          <div className="fade-up space-y-8">

            {/* Header row */}
            <div className="flex items-start justify-between flex-wrap gap-3">
              <div>
                <p className="text-[10px] mono uppercase tracking-[0.2em] text-[#444] mb-1">
                  Competitive Intelligence Report
                </p>
                <h2 className="text-xl font-bold text-[#efefef]">{company}</h2>
              </div>
              <div className="flex gap-2 flex-wrap">
                {job.final_report && (
                  <button
                    onClick={copyReport}
                    className="px-3 py-1.5 rounded border border-[#1e1e1e] text-[11px] mono text-[#444] hover:text-[#22d3ee] hover:border-[#22d3ee]/30 transition-colors"
                  >
                    {copied ? "copied ✓" : "copy report"}
                  </button>
                )}
                <button
                  onClick={reset}
                  className="px-3 py-1.5 rounded border border-[#22d3ee]/40 text-[11px] mono text-[#22d3ee] hover:bg-[#22d3ee]/10 transition-colors"
                >
                  new analysis →
                </button>
              </div>
            </div>

            {/* KPIs */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <KpiCard
                label="Status"
                value={job.status.replace(/_/g, " ")}
                color={job.status === "completed" ? "#4ade80" : "#f87171"}
              />
              <KpiCard
                label="Latency"
                value={fmtMs(job.latency_ms)}
                color="#22d3ee"
                sub="end-to-end"
              />
              <KpiCard
                label="Est. Cost"
                value={`$${(job.estimated_cost_usd ?? 0).toFixed(4)}`}
                color="#fbbf24"
              />
              <KpiCard
                label="Citations"
                value={String(job.citations.length)}
                color="#a78bfa"
                sub="sources referenced"
              />
            </div>

            {/* Error banner */}
            {job.status !== "completed" && (
              <div className="p-4 bg-[#f87171]/10 border border-[#f87171]/30 rounded-lg">
                <p className="text-[#f87171] text-sm mono">
                  {job.error ?? `Run ended with status: ${job.status}`}
                </p>
              </div>
            )}

            {/* Report */}
            {job.final_report && (
              <div>
                <SectionLabel>Report</SectionLabel>
                <div className="bg-[#0f0f0f] border border-[#1e1e1e] rounded-xl p-6 sm:p-8">
                  <MarkdownReport content={job.final_report} />
                </div>
              </div>
            )}

            {/* Citations table */}
            {job.citations.length > 0 && (
              <div>
                <SectionLabel>Source Citations · {job.citations.length} references</SectionLabel>
                <div className="bg-[#0f0f0f] border border-[#1e1e1e] rounded-xl overflow-hidden">
                  <div className="overflow-x-auto">
                    <table className="w-full text-[11px]">
                      <thead>
                        <tr className="border-b border-[#1a1a1a]">
                          {["Agent", "Source", "Excerpt"].map(h => (
                            <th
                              key={h}
                              className="text-left px-4 py-3 mono text-[#444] font-medium uppercase tracking-wider"
                            >
                              {h}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {job.citations.map((c, i) => (
                          <tr
                            key={i}
                            className={`border-b border-[#111] hover:bg-[#111] transition-colors ${
                              i % 2 === 0 ? "bg-[#0a0a0a]" : ""
                            }`}
                          >
                            <td className="px-4 py-3 mono text-[#555]">
                              {c.agent_name.replace(/_/g, " ")}
                            </td>
                            <td className="px-4 py-3">
                              <Tag color="#22d3ee">{c.source}</Tag>
                            </td>
                            <td className="px-4 py-3 text-[#555] max-w-xs truncate">{c.excerpt}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* ── FOOTER ── */}
      <footer className="border-t border-[#141414] mt-20 py-6">
        <div className="max-w-5xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-3">
          <p className="text-[11px] mono text-[#2a2a2a]">
            market_intel_agent · langgraph · nemotron · next.js 14
          </p>
          <div className="flex gap-2 flex-wrap justify-center">
            {(Object.entries(SCOPE_META) as [ResearchScope, typeof SCOPE_META[ResearchScope]][]).map(([k, m]) => (
              <Tag key={k} color={m.color}>{m.label}</Tag>
            ))}
          </div>
        </div>
      </footer>
    </div>
  );
}
