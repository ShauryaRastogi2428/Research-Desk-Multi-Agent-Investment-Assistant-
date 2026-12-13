"""Streamlit entrypoint for The Research Desk (local or Streamlit Community Cloud)."""

import asyncio
import os
import sys
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

# Ensure backend/app is importable regardless of working directory
_ROOT = Path(__file__).resolve().parent
_BACKEND = _ROOT / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))

# Bridge Streamlit Cloud secrets into environment variables before loading Settings
try:
    for _k, _v in st.secrets.items():
        if isinstance(_v, str) and _v.strip() and not os.environ.get(_k):
            os.environ[_k] = _v
except Exception:  # noqa: BLE001
    pass

from app.core.config import get_settings  # noqa: E402
from app.graph.orchestrator import ResearchOrchestrator  # noqa: E402
from app.llm.factory import get_llm_client  # noqa: E402
from app.schemas.research import ResearchState  # noqa: E402
from app.services.memory_service import ResearchMemoryService  # noqa: E402

DEMO_QUERY = (
    "Analyse Reliance Industries for a long-term research view. Identify the strongest bull "
    "and bear arguments, major risks, recent catalysts, contradictions in the available "
    "evidence, and explain how confident the research is."
)

st.set_page_config(
    page_title="The Research Desk — Multi-Agent Investment Intelligence",
    page_icon="📊",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2.8rem !important;
        max-width: 1280px;
    }
    .stApp {
        background-color: #0b0d18;
        background-image:
            radial-gradient(ellipse 80% 50% at 50% -10%, rgba(56, 189, 248, 0.08), transparent),
            radial-gradient(ellipse 60% 40% at 85% 10%, rgba(139, 92, 246, 0.06), transparent);
    }
    .rd-card {
        background: linear-gradient(180deg, rgba(22, 26, 48, 0.96) 0%, rgba(16, 19, 36, 0.98) 100%);
        border: 1px solid rgba(148, 163, 184, 0.12);
        border-radius: 16px;
        padding: 18px 20px;
        margin-bottom: 14px;
        box-shadow: 0 14px 36px -14px rgba(0, 0, 0, 0.65);
    }
    .rd-inset {
        background-color: rgba(11, 14, 27, 0.72);
        border: 1px solid rgba(148, 163, 184, 0.08);
        border-radius: 12px;
        padding: 12px 14px;
    }
    .rd-badge {
        display: inline-block;
        padding: 3px 10px;
        border-radius: 9999px;
        font-size: 11px;
        font-weight: 600;
        background: rgba(56, 189, 248, 0.14);
        color: #67e8f9;
        border: 1px solid rgba(56, 189, 248, 0.3);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _format_num(val: float | None, suffix: str = "") -> str:
    if val is None:
        return "N/A"
    if abs(val) >= 1e12:
        return f"{val / 1e12:.2f}T{suffix}"
    if abs(val) >= 1e9:
        return f"{val / 1e9:.2f}B{suffix}"
    if abs(val) >= 1e6:
        return f"{val / 1e6:.2f}M{suffix}"
    return f"{val:,.2f}{suffix}"


def _get_services() -> tuple[ResearchOrchestrator, ResearchMemoryService]:
    if "orchestrator" not in st.session_state:
        st.session_state.orchestrator = ResearchOrchestrator()
    if "memory_service" not in st.session_state:
        st.session_state.memory_service = ResearchMemoryService(use_db=False)
    return st.session_state.orchestrator, st.session_state.memory_service


def _run_async(coro):  # type: ignore[no-untyped-def]
    try:
        return asyncio.run(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


get_settings.cache_clear()
settings = get_settings()
llm_client = get_llm_client()

# Header
col_title, col_status = st.columns([4, 1])
with col_title:
    st.title("THE RESEARCH DESK")
    st.caption("Multi-Agent Investment Intelligence & Debate Engine")
with col_status:
    llm_label = f"LLM: {settings.llm_model}" if llm_client.is_configured else "LLM: Deterministic"
    st.markdown(
        f'<div style="text-align:right;margin-top:16px;">'
        f'<span class="rd-badge">{llm_label}</span></div>',
        unsafe_allow_html=True,
    )

# Search Bar
with st.form("research_form", clear_on_submit=False):
    c1, c2, c3, c4 = st.columns([5, 1, 1.3, 1.4])
    with c1:
        query_input = st.text_input(
            "Company, Ticker, or Research Question",
            value=st.session_state.get("query_input", "RELIANCE.NS"),
            label_visibility="collapsed",
            placeholder="Search company, ticker (RELIANCE.NS, TCS, AAPL) or question...",
        )
    with c2:
        period_input = st.selectbox(
            "Period", ["1mo", "3mo", "6mo", "1y"], index=2, label_visibility="collapsed"
        )
    with c3:
        run_clicked = st.form_submit_button(
            "Run Research", type="primary", use_container_width=True
        )
    with c4:
        demo_clicked = st.form_submit_button("Demo: Reliance", use_container_width=True)

if demo_clicked:
    query_input = DEMO_QUERY
    st.session_state.query_input = DEMO_QUERY
    run_clicked = True

if run_clicked and query_input.strip():
    st.session_state.query_input = query_input.strip()
    orchestrator, memory = _get_services()
    with st.spinner("Running LangGraph multi-agent investigation..."):
        state: ResearchState = _run_async(
            orchestrator.run(user_query=query_input.strip(), period=period_input)
        )
        _run_async(memory.save_run(state))
        st.session_state.latest_state = state

state: ResearchState | None = st.session_state.get("latest_state")

if state is None:
    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown(
            '<div class="rd-card"><h4>Evidence-Grounded Research Workflow</h4>'
            "<p style='color:#94a3b8;font-size:13px;'>Enter any public ticker "
            "(such as <code>RELIANCE.NS</code>, <code>TCS</code>, <code>AAPL</code>, "
            "<code>MSFT</code>) or a full research question. Specialist LangGraph agents "
            "investigate financials, news, technicals, and peers in parallel, normalize "
            "evidence, surface contradictions, and adjudicate a Bull-vs-Bear debate.</p></div>",
            unsafe_allow_html=True,
        )
    with c_right:
        st.markdown(
            '<div class="rd-card"><h4>Research & Education Disclaimer</h4>'
            "<p style='color:#94a3b8;font-size:13px;'>The Research Desk is an AI-assisted "
            "research and education tool. It does not guarantee returns and does not replace "
            "professional financial advice or the user's own judgment.</p></div>",
            unsafe_allow_html=True,
        )
elif state.status == "failed":
    st.error(" | ".join(state.errors) if state.errors else "Research run failed.")
else:
    market = state.snapshot.market_data if state.snapshot else None
    profile = state.snapshot.profile if state.snapshot else None
    fin = state.financial_result.metrics if state.financial_result else None
    tech = state.technical_result.indicators if state.technical_result else None

    # Company Header KPIs
    st.subheader(f"{state.company_name or state.ticker} ({state.ticker})")
    if profile and (profile.exchange or profile.sector):
        st.caption(f"{profile.exchange or ''} · {profile.sector or ''} · {profile.industry or ''}")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(
        "Price",
        f"{market.current_price:,.2f} {market.currency or ''}".strip()
        if market and market.current_price is not None
        else "N/A",
        f"{market.day_change_percent:+.2f}%"
        if market and market.day_change_percent is not None
        else None,
    )
    m2.metric("Market Cap", _format_num(market.market_cap if market else None))
    m3.metric(
        "Research Confidence",
        f"{state.confidence.total_score:.1f} / 100" if state.confidence else "—",
    )
    m4.metric(
        "Judge Verdict",
        state.judge_verdict.stronger_side.upper() if state.judge_verdict else "—",
    )

    # Top Bento Row: Reference-style Gradient Pill Bars + Price Trajectory
    total_ev = len(state.evidence)
    total_risks_conflicts = len(state.contradictions) + len(state.risks)
    total_open = len(state.thesis.open_questions) if state.thesis else 0
    done_agents = len(state.completeness.completed_agents) if state.completeness else 0
    all_agents = max(1, len(state.agent_statuses) or 4)

    ev_pct = min(100, max(15, round((done_agents / all_agents) * 100)))
    risk_pct = min(100, max(12, total_risks_conflicts * 10))
    open_pct = min(100, max(10, total_open * 16))

    pipe_col, chart_col = st.columns([1, 1.35])
    with pipe_col:
        st.markdown(
            f"""
            <div class="rd-card">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;">
                <span style="font-size:15px;font-weight:600;color:#fff;">Research Pipeline</span>
                <span style="font-size:12px;color:#94a3b8;">Agents: <strong style="color:#e2e8f0;">{done_agents}/{all_agents}</strong></span>
              </div>
              <div style="display:grid;grid-template-columns:115px 1fr 28px;align-items:center;gap:10px;margin-bottom:16px;">
                <span style="font-size:12px;color:#cbd5e1;">● Evidence</span>
                <div style="height:22px;border-radius:9999px;background:#1b2038;padding:3px;">
                  <div style="width:{ev_pct}%;height:100%;border-radius:9999px;background:linear-gradient(90deg,#4f46e5 0%,#3b82f6 55%,#38bdf8 100%);box-shadow:0 0 14px rgba(56,189,248,0.35);display:flex;justify-content:flex-end;align-items:center;padding-right:4px;">
                    <span style="width:9px;height:9px;border-radius:9999px;background:#fff;"></span>
                  </div>
                </div>
                <span style="font-size:12px;font-weight:600;color:#e2e8f0;text-align:right;">{total_ev}</span>
              </div>
              <div style="display:grid;grid-template-columns:115px 1fr 28px;align-items:center;gap:10px;margin-bottom:16px;">
                <span style="font-size:12px;color:#cbd5e1;">● Risks &amp; Conflicts</span>
                <div style="height:22px;border-radius:9999px;background:#1b2038;padding:3px;">
                  <div style="width:{risk_pct}%;height:100%;border-radius:9999px;background:linear-gradient(90deg,#7c3aed 0%,#c026d3 60%,#e879f9 100%);box-shadow:0 0 14px rgba(217,70,239,0.35);display:flex;justify-content:flex-end;align-items:center;padding-right:4px;">
                    <span style="width:9px;height:9px;border-radius:9999px;background:#fff;"></span>
                  </div>
                </div>
                <span style="font-size:12px;font-weight:600;color:#e2e8f0;text-align:right;">{total_risks_conflicts}</span>
              </div>
              <div style="display:grid;grid-template-columns:115px 1fr 28px;align-items:center;gap:10px;">
                <span style="font-size:12px;color:#cbd5e1;">● Open Questions</span>
                <div style="height:22px;border-radius:9999px;background:#1b2038;padding:3px;">
                  <div style="width:{open_pct}%;height:100%;border-radius:9999px;background:linear-gradient(90deg,#ea580c 0%,#f59e0b 60%,#fbbf24 100%);box-shadow:0 0 14px rgba(245,158,11,0.35);display:flex;justify-content:flex-end;align-items:center;padding-right:4px;">
                    <span style="width:9px;height:9px;border-radius:9999px;background:#fff;"></span>
                  </div>
                </div>
                <span style="font-size:12px;font-weight:600;color:#e2e8f0;text-align:right;">{total_open}</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with chart_col:
        st.markdown(f"**Price Trajectory ({state.period.upper()})**")
        if market and market.price_history:
            bars = market.price_history
            step = max(1, len(bars) // 10)
            dates = [b.date.strftime("%Y-%m-%d") for b in bars]
            closes = [round(b.close, 2) for b in bars]
            dot_sizes = [6 if (i % step == 0 or i == len(bars) - 1) else 0 for i in range(len(bars))]
            fig = go.Figure(
                go.Scatter(
                    x=dates,
                    y=closes,
                    mode="lines+markers",
                    line={"color": "#7dd3fc", "width": 2.5},
                    marker={
                        "size": dot_sizes,
                        "color": "#ffffff",
                        "line": {"color": "#38bdf8", "width": 1.5},
                    },
                    fill="tozeroy",
                    fillcolor="rgba(56, 189, 248, 0.14)",
                )
            )
            fig.update_layout(
                paper_bgcolor="rgba(19,22,41,0.95)",
                plot_bgcolor="rgba(11,13,24,0.65)",
                font={"color": "#94a3b8", "size": 11},
                margin={"l": 10, "r": 10, "t": 10, "b": 10},
                height=230,
                xaxis={"showgrid": False},
                yaxis={"autorange": True, "gridcolor": "rgba(148,163,184,0.1)"},
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No price history available.")

    # Vertical Capsule Bars for Research Confidence Dimensions
    if state.confidence:
        short_map = {
            "Evidence Completeness": "Completeness",
            "Source Quality": "Quality",
            "Data Freshness": "Freshness",
            "Cross-Source Agreement": "Agreement",
            "Calculation Consistency": "Consistency",
            "Contradiction Burden": "Clarity",
        }
        caps_html = ""
        for d in state.confidence.dimensions:
            pct = max(8, min(100, round((d.score / d.max_score) * 100)))
            lbl = short_map.get(d.name, d.name)
            caps_html += (
                f'<div style="display:flex;flex-direction:column;align-items:center;text-align:center;">'
                f'<div style="height:125px;width:26px;border-radius:9999px;background:#1b2038;padding:4px;display:flex;align-items:flex-end;">'
                f'<div style="width:100%;height:{pct}%;border-radius:9999px;background:linear-gradient(180deg,#67e8f9 0%,#38bdf8 52%,#6366f1 100%);box-shadow:0 0 14px rgba(56,189,248,0.35);"></div>'
                f'</div>'
                f'<span style="margin-top:8px;font-size:12px;font-weight:500;color:#e2e8f0;">{lbl}</span>'
                f'<span style="font-size:11px;color:#94a3b8;">{d.score}/{d.max_score}</span>'
                f'</div>'
            )
        st.markdown(
            f'<div class="rd-card">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px;">'
            f'<span style="font-size:15px;font-weight:600;color:#fff;">Research Confidence Dimensions</span>'
            f'<span style="font-size:20px;font-weight:700;color:#67e8f9;">{state.confidence.total_score:.1f} <span style="font-size:12px;color:#94a3b8;">/ 100</span></span>'
            f'</div>'
            f'<div style="display:grid;grid-template-columns:repeat(6,1fr);gap:12px;">{caps_html}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    # Tabs
    t_over, t_fin, t_tech, t_news, t_comp, t_risk = st.tabs(
        ["Overview", "Financials", "Technical", "News", "Competitors", "Risks & Catalysts"]
    )
    with t_over:
        o1, o2 = st.columns(2)
        o1.info(state.financial_result.summary if state.financial_result else "Unavailable")
        o2.info(state.news_result.summary if state.news_result else "Unavailable")
    with t_fin:
        if state.financial_result:
            st.write(state.financial_result.summary)
            st.caption(state.financial_result.health_assessment)
            if fin:
                f1, f2, f3, f4 = st.columns(4)
                f1.metric("Revenue", _format_num(fin.revenue))
                f2.metric(
                    "Op. Margin",
                    f"{fin.operating_margin * 100:.2f}%"
                    if fin.operating_margin is not None
                    else "N/A",
                )
                f3.metric(
                    "Trailing P/E",
                    f"{fin.pe_trailing:.2f}x" if fin.pe_trailing is not None else "N/A",
                )
                f4.metric("Free Cash Flow", _format_num(fin.free_cash_flow))
    with t_tech:
        if state.technical_result and tech:
            st.write(state.technical_result.summary)
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Trend Regime", tech.trend_regime)
            k2.metric("RSI (14)", str(tech.rsi_14) if tech.rsi_14 is not None else "N/A")
            k3.metric(
                "30d Vol %",
                f"{tech.volatility_30d_annualized}%"
                if tech.volatility_30d_annualized is not None
                else "N/A",
            )
            k4.metric(
                "Max Drawdown",
                f"{tech.max_drawdown_pct}%" if tech.max_drawdown_pct is not None else "N/A",
            )
    with t_news:
        if state.news_result:
            st.write(f"Overall sentiment: **{state.news_result.overall_sentiment}**")
            for ev in state.news_result.events:
                st.markdown(
                    f"- [{ev.title}]({ev.url}) — *{ev.source_name}* "
                    f"(`{ev.event_type}`, `{ev.direction}`)"
                )
    with t_comp:
        if state.competitor_result:
            st.write(state.competitor_result.summary)
            if state.competitor_result.peers:
                st.dataframe(
                    [p.model_dump() for p in state.competitor_result.peers],
                    use_container_width=True,
                )
    with t_risk:
        r_col, c_col = st.columns(2)
        with r_col:
            st.markdown(f"**Risks ({len(state.risks)})**")
            for r in state.risks:
                st.warning(f"**[{r.severity.upper()} · {r.category}] {r.title}** — {r.description}")
        with c_col:
            st.markdown(f"**Catalysts ({len(state.catalysts)})**")
            for c in state.catalysts:
                st.success(f"**[{c.category}] {c.title}** — {c.description}")

    # Bull vs Bear Debate + Judge
    st.divider()
    st.subheader("Bull vs Bear Debate & Judge Verdict")
    if state.judge_verdict:
        st.info(
            f"**Judge Verdict ({state.judge_verdict.stronger_side.upper()})** — "
            f"Bull={state.judge_verdict.bull_evidence_score:.2f} vs "
            f"Bear={state.judge_verdict.bear_evidence_score:.2f}\n\n"
            f"{state.judge_verdict.summary}\n\n*{state.judge_verdict.uncertainty_preserved}*"
        )
    b_col, br_col = st.columns(2)
    with b_col:
        st.markdown(f"**Bull Case ({len(state.bull_arguments)})**")
        for arg in state.bull_arguments:
            st.markdown(
                f'<div class="rd-card"><strong>#{arg.rank} {arg.title}</strong> '
                f'<span class="rd-badge">{arg.strength * 100:.0f}%</span>'
                f"<p style='font-size:13px;color:#cbd5e1;margin-top:6px;'>{arg.claim}</p>"
                f"<p style='font-size:11px;color:#94a3b8;'>"
                f"Evidence: {', '.join(arg.evidence_ids)}</p></div>",
                unsafe_allow_html=True,
            )
    with br_col:
        st.markdown(f"**Bear Case ({len(state.bear_arguments)})**")
        for arg in state.bear_arguments:
            badge_txt = f"{arg.risk_nature or 'risk'} · {arg.strength * 100:.0f}%"
            st.markdown(
                f'<div class="rd-card"><strong>#{arg.rank} {arg.title}</strong> '
                f'<span class="rd-badge">{badge_txt}</span>'
                f"<p style='font-size:13px;color:#cbd5e1;margin-top:6px;'>{arg.claim}</p>"
                f"<p style='font-size:11px;color:#94a3b8;'>"
                f"Evidence: {', '.join(arg.evidence_ids)}</p></div>",
                unsafe_allow_html=True,
            )

    # Contradictions
    st.subheader(f"Contradictions & Open Questions ({len(state.contradictions)})")
    if not state.contradictions:
        st.caption("No material contradictions detected.")
    for c in state.contradictions:
        with st.expander(f"[{c.severity.upper()} · {c.status}] {c.title}", expanded=True):
            st.write(f"**{c.agent_a}:** {c.claim_a}")
            st.write(f"**{c.agent_b}:** {c.claim_b}")
            st.caption(f"{c.explanation} | Open Question: {c.investigation_question}")

    # Evidence Timeline
    st.subheader(f"Evidence Timeline ({len(state.evidence)})")
    ev_filter = st.radio("Filter Evidence", ["ALL", "FACT", "CALCULATION"], horizontal=True)
    shown_ev = (
        state.evidence
        if ev_filter == "ALL"
        else [e for e in state.evidence if e.claim_type == ev_filter]
    )
    for ev in shown_ev[:20]:
        url_part = f" · [Source]({ev.source_url})" if ev.source_url else ""
        st.markdown(
            f"- `{ev.id}` **[{ev.claim_type}]** {ev.claim} "
            f"*(Reliability {ev.reliability * 100:.0f}% · {ev.source_name}{url_part})*"
        )

    # Thesis & What Changed
    if state.thesis:
        st.divider()
        st.subheader("Final Research Thesis")
        st.write(state.thesis.executive_summary)
        st.success(state.thesis.thesis_statement)
        st.caption(state.thesis.disclaimer)

    _, memory = _get_services()
    prev = _run_async(memory.get_previous_run(state))
    changes = memory.compare_runs(state, prev)
    st.subheader("What Changed Since Last Run?")
    st.write(changes.summary)
