# The Research Desk

**Multi-Agent Investment Intelligence & Debate Engine**
<img width="1968" height="1120" alt="image" src="https://github.com/user-attachments/assets/21919429-717a-4d38-8359-4f3f8214ec12" />


> **Disclaimer:** The Research Desk is an AI-assisted research and education tool. It does not guarantee returns and does not replace professional financial advice or the user's own judgment.

## Architecture Overview
 <img width="3331" height="1338" alt="image" src="https://github.com/user-attachments/assets/36dc8c1a-80d3-4e15-be01-d8dac0b42062" />
- **Frontend:** Next.js 15, TypeScript, Tailwind CSS, Recharts (`frontend/`)
- **Backend:** FastAPI, Python, Pydantic (`backend/`)
- **Orchestration:** LangGraph (`backend/app/graph/orchestrator.py`)
- **LLM Layer:** Replaceable model interface (`backend/app/llm/`) supporting OpenAI structured outputs and deterministic evidence-only fallback
- **Persistence & Retrieval:** PostgreSQL + `pgvector`
- **Cache:** Redis
- **Deployment:** Docker & Docker Compose (`docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`)
```mermaid
<img width="3331" height="1338" alt="image" src="https://github.com/user-attachments/assets/934cc9ae-9e83-49a0-ae93-4234f9d8ac7b" />

flowchart TD
    User["User (Next.js / Streamlit UI)"] --> API["FastAPI Backend & Orchestrator (LangGraph)"]
    API --> DataLayer["Data Layer (Yahoo Finance, News RSS/NewsAPI, SEC EDGAR)"]
    DataLayer --> Cache["Redis Cache"]
    API --> Specialists["Parallel Agents: Financial | News | Technical | Competitor"]
    Specialists --> Evidence["Evidence Normalizer & Contradiction Engine"]
    Evidence --> Debate["Bull Agent <-> Bear Agent -> Judge Agent"]
    Debate --> Synthesis["Risk Agent -> Thesis Agent -> Confidence Scorer"]
    Synthesis --> LLM["Replaceable LLM Layer (OpenAI / Deterministic Fallback)"]
    Synthesis --> DB["PostgreSQL + pgvector (Research Memory)"]
    Synthesis --> User
```

*Caption: System architecture showing the user interface, FastAPI/LangGraph orchestrator, external data sources, specialist agents, debate/synthesis pipeline, and PostgreSQL/Redis persistence.*
## Core Multi-Agent Pipeline

1. **Orchestrator (`plan_and_fetch`)** — Parses company/ticker/horizon and retrieves live market, financial, news, and SEC EDGAR filing data.
2. **Parallel Specialist Agents** — `FinancialAgent`, `NewsAgent`, `TechnicalAgent`, and `CompetitorAgent`.
3. **Evidence Normalizer (`EvidenceAgent`)** — Assigns `EV-*` IDs, preserves source metadata/timestamps, and links `FACT` / `CALCULATION` / `INTERPRETATION` claims.
4. **Contradiction Engine (`ContradictionAgent`)** — Flags narrative-vs-metric, interpretation, numerical, and freshness conflicts.
5. **Debate (`BullAgent` ↔ `BearAgent` → `JudgeAgent`)** — Opposing evidence-cited cases adjudicated without profit predictions.
6. **Synthesis (`RiskAgent` → `ThesisAgent` → `ConfidenceScorer`)** — Categorized risks, catalysts, structured thesis, and transparent 0–100 Research Confidence Score.
7. **Research Memory (`ResearchMemoryService`)** — Persists runs and computes run-over-run metric, risk, verdict, and evidence diffs.

## Environment Setup

```powershell
Copy-Item .env.example .env
```

Set `OPENAI_API_KEY` (and optionally `NEWS_API_KEY`) in `.env`. Without `OPENAI_API_KEY`, agents run in deterministic evidence-only mode.

## Quick Start with Docker Compose

Run the full stack (PostgreSQL + `pgvector`, Redis, FastAPI backend, Next.js frontend):

```powershell
docker compose up --build -d
```

- Frontend Dashboard: `http://localhost:3000`
- Backend API Docs: `http://localhost:8000/docs`

For local development with only Postgres & Redis in Docker:

```powershell
docker compose up -d postgres redis
```

## Local Development & Verification

### Backend (`backend/`)
```powershell
cd backend
uv sync --extra dev
uv run uvicorn app.main:app --reload --port 8000
```

Lint, test, and run the offline evaluation suite:
```powershell
cd backend
.venv\Scripts\ruff.exe check .
.venv\Scripts\pytest.exe -v
$env:PYTHONPATH="."; .venv\Scripts\python.exe ..\scripts\evaluate.py
```

### Frontend (`frontend/`)
```powershell
cd frontend
npm install
npm run dev
```

Typecheck, lint, and build:
```powershell
cd frontend
npm run typecheck
npm run lint
npm run build
```

## API Endpoints

- `GET /health` & `GET /api/health` — Liveness & dependency readiness
- `GET /api/company/search?q=...` — Company / ticker search
- `GET /api/company/{ticker}` — Raw market, financial, news, and filing snapshot
- `GET /api/company/{ticker}/history` — Saved research run history
- `POST /api/research` — Execute a multi-agent research run
- `GET /api/research/{run_id}` — Full `ResearchState`
- `GET /api/research/{run_id}/status` — Agent statuses & completeness
- `GET /api/research/{run_id}/evidence` — Normalized evidence records
- `GET /api/research/{run_id}/contradictions` — Detected conflicts
- `GET /api/research/{run_id}/debate` — Bull, Bear, and Judge verdict
- `GET /api/research/{run_id}/report` — Final thesis, risks, catalysts, and confidence breakdown
- `GET /api/research/{run_id}/changes` — Comparison against previous run

## Cloud Deployment (Render / Railway)

1. Provision managed **PostgreSQL** (with `pgvector` enabled) and **Redis**.
2. Deploy `backend/Dockerfile` as a web service on port `8000` with `.env` variables (`DATABASE_URL`, `REDIS_URL`, `OPENAI_API_KEY`, `CORS_ORIGINS`).
3. Deploy `frontend/Dockerfile` as a web service on port `3000` with build arg/env `NEXT_PUBLIC_API_BASE_URL` pointing to the deployed backend URL.

## Project Video Link
https://drive.google.com/file/d/1dwDaTYWuNOPQ2EdFU1gZq7-4oakXtWwG/view?usp=sharing

## Streamlit Deployment (Local & Streamlit Community Cloud)

Run locally:
```powershell
backend\.venv\Scripts\streamlit.exe run streamlit_app.py
```

Deploy on [Streamlit Community Cloud](https://d6wagz4uxyml7zff4muwgu.streamlit.app/):
1. Connect repository `ShauryaRastogi2428/Research-Desk-Multi-Agent-Investment-Assistant-` (branch `main`).
2. Set **Main file path** to `streamlit_app.py` (dependencies are read from `requirements.txt`).
3. In **App Settings → Secrets**, add:
   ```toml
   OPENAI_API_KEY = "sk-your-openai-key"
   ```
