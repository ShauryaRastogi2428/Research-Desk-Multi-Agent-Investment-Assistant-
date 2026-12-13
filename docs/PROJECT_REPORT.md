# THE RESEARCH DESK

### Multi-Agent Investment Intelligence & Debate Engine

---

## Project Description

**THE RESEARCH DESK** is an evidence-grounded multi-agent investment research system that turns a company name, stock ticker, or research question into a structured, traceable investment thesis in seconds. Manual equity research requires gathering fragmented financial statements, price charts, news headlines, and peer metrics while reconciling conflicting claims; this system automates that investigation for retail investors, analysts, and finance learners.

The platform is built with a **Python + FastAPI** backend, **LangGraph** for multi-agent orchestration, **Pydantic** for strict schema validation, **PostgreSQL + pgvector** for persistence, **Redis** for caching, and **Next.js + TypeScript** alongside **Streamlit** for interactive dashboards. A replaceable model layer supports OpenAI structured outputs while falling back cleanly to deterministic rule-based synthesis when no API key is configured.

The defining design choice is **evidence grounding with structured disagreement**. Rather than producing a generic AI summary or a single buy/sell label, every claim is tagged as `FACT`, `CALCULATION`, `INTERPRETATION`, or `THESIS`, linked to source URLs and timestamps, tested for cross-agent contradictions, debated by opposing **Bull** and **Bear** agents before a neutral **Judge**, and scored with a transparent **0–100 Research Confidence Score**.

