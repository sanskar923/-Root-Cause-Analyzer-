# AI Incident Root Cause Analyzer

Enterprise-grade FastAPI and Streamlit platform for AI-assisted incident root cause analysis. The system accepts monitoring webhooks, enriches incidents with logs, recent commits, Kubernetes telemetry, database metrics, historical RAG context, and financial impact calculations, then sends an actionable RCA to Slack or the console.

## What It Does

When an incident webhook arrives, the API immediately returns `202 Accepted` and processes the incident in the background:

1. Fetches logs, commits, Kubernetes metrics, and database slow-query telemetry.
2. Searches a local SQLite RAG knowledge base for similar historical incidents.
3. Calculates direct revenue loss and engineering triage cost.
4. Generates an SRE-grade incident report with OpenAI when available.
5. Falls back to deterministic local analysis if OpenAI is unavailable.
6. Sends a Slack Block Kit report with interactive buttons or prints to console.
7. Stores incident history for analytics dashboards.

## Features

- FastAPI incident ingestion API
- Streamlit analytics dashboard
- Slack Block Kit notifications with interactive buttons
- Simulated rollback action endpoint
- Local SQLite RAG service for historical incident context
- Financial cost impact calculator
- Multi-source telemetry support for Kubernetes and database metrics
- SQLite incident history store
- OpenAI and Slack error boundaries so failed external calls do not crash the pipeline

## Requirements

- Python 3.10+
- Optional OpenAI API key for managed LLM analysis
- Optional Slack incoming webhook for Slack delivery

## Quick Start

### 1. Create a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy the example file:

```bash
cp .env.example .env
```

Example `.env`:

```env
OPENAI_API_KEY=sk-your-openai-key
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/T000/B000/XXXXXXXX
LLM_MODEL=gpt-4o
```

`OPENAI_API_KEY` and `SLACK_WEBHOOK_URL` are optional for local demos. If OpenAI is unavailable, the analyzer uses a deterministic local fallback. If Slack delivery fails or is not configured, the report is printed to the server console.

## Run The Platform

Start the FastAPI backend:

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the Streamlit dashboard in another terminal:

```bash
streamlit run dashboard.py --server.address 127.0.0.1 --server.port 8501
```

Open:

- API health: http://127.0.0.1:8000
- API docs: http://127.0.0.1:8000/docs
- Dashboard: http://127.0.0.1:8501

## Run A Demo Incident

With the backend running:

```bash
python simulate_advanced_alert.py
```

Expected response:

```json
{
  "status": "queued",
  "message": "Incident INC-2026-ADV-001 has been queued for AI root cause analysis and notification.",
  "incident_id": "INC-2026-ADV-001"
}
```

After a few seconds, refresh the dashboard to see incident history, cost impact, revenue protected, and AI diagnosis accuracy.

## API Reference

### `GET /`

Health check.

```json
{
  "status": "healthy",
  "service": "ai-incident-analyzer",
  "version": "2.0.0"
}
```

### `POST /webhook/incident`

Queues a full incident analysis job.

Example request:

```json
{
  "incident_id": "INC-2026-ADV-001",
  "title": "Payment API - Critical: Pool Exhaustion + OOM Cascade",
  "service_name": "payment-api",
  "severity": "critical",
  "timestamp": "2026-05-31T10:10:48Z",
  "company_hourly_revenue": 150000.0,
  "downtime_minutes": 52.0,
  "k8s_metrics": [
    "Pod payment-api-7f8c9d-kl2mx: OOMKilled - container exceeded memory limit (512Mi)",
    "CPU Throttling > 85% sustained for 12 minutes on deployment/payment-api"
  ],
  "db_slow_queries": [
    "Slow Query: SELECT * FROM orders WHERE status='pending' (Took 8.4s)",
    "Connection pool utilization: 100% (50/50 connections active)"
  ],
  "custom_logs": [
    "DatabaseTimeoutException in connection pool",
    "HTTP 503 returned for POST /v1/charges - all worker threads blocked on pool exhaustion"
  ],
  "custom_commits": [
    {
      "commit": "a1b2c3d",
      "author": "Sarah",
      "message": "Downscale DB pool timeout from 30s to 2s",
      "timestamp": "2026-05-24T13:50:00Z"
    }
  ]
}
```

`average_hourly_revenue` is also accepted as an alias for `company_hourly_revenue`.

### `POST /webhook/slack-actions`

Receives URL-encoded Slack interactive button payloads.

Supported actions:

- `approve_rollback`: simulates a GitHub revert action and logs the selected commit.
- `mute_alert`: simulates muting an alert for four hours.

Rollback response example:

```text
[EXECUTION] Successfully triggered automated GitHub Git Revert Action for commit a1b2c3d! Initiated by @engineer.
```

### `GET /api/incidents`

Returns persisted incident history.

### `GET /api/analytics`

Returns dashboard metrics:

- Total incidents
- Total estimated financial loss
- Revenue protected
- Average AI diagnosis accuracy
- Service-level cost breakdown

## Project Structure

```text
project/
|-- requirements.txt
|-- README.md
|-- dashboard.py
|-- simulate_alert.py
|-- simulate_advanced_alert.py
|-- app/
|   |-- config.py
|   |-- main.py
|   |-- models.py
|   |-- services/
|       |-- analyzer.py
|       |-- context_fetcher.py
|       |-- cost_calculator.py
|       |-- incident_store.py
|       |-- notifier.py
|       |-- vector_rag.py
|-- data/
    |-- incidents.db
    |-- incident_rag.db
```

## Configuration

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | No | `None` | Enables OpenAI RCA generation. Local fallback is used when missing or unavailable. |
| `SLACK_WEBHOOK_URL` | No | `None` | Slack incoming webhook URL. Console output is used when missing or unavailable. |
| `LLM_MODEL` | No | `gpt-4o` | OpenAI model identifier. |
| `CHROMA_DB_PATH` | No | `data/chroma` | Reserved path for Chroma-compatible local storage. |
| `INCIDENT_HISTORY_DB_PATH` | No | `data/incidents.db` | SQLite incident history database. |
| `RAG_SQLITE_DB_PATH` | No | `data/incident_rag.db` | SQLite RAG knowledge base. |
| `COMPANY_HOURLY_REVENUE` | No | `125000` | Baseline hourly revenue for cost modeling. |
| `ENGINEERING_HOURLY_COST` | No | `350` | Estimated engineering triage cost per hour. |
| `DEFAULT_DOWNTIME_MINUTES` | No | `45` | Used when payload omits downtime. |

## Cost Model

The calculator estimates:

```text
direct lost revenue = hourly revenue * downtime hours * service revenue weight
engineering cost = engineering hourly cost * max(downtime hours, 0.25)
total estimated loss = direct lost revenue + engineering cost
```

Built-in service weights:

- `payment-api`: 55%
- `user-service`: 30%
- unknown services: 15%

## RAG Knowledge Base

The local RAG store is implemented in `app/services/vector_rag.py` with SQLite and deterministic keyword-vector matching. It is pre-seeded with:

- March 12 outage resolved by clearing Redis cache and scaling the cache cluster.
- Jan 05 outage resolved by expanding database pool connections and reverting aggressive timeout changes.

New incident resolutions are stored after processing, so later incidents can reference them.

## Slack Interactions

Slack reports include two buttons:

- `Approve Rollback`: sends `value="action_rollback_<commit_id>"` to `/webhook/slack-actions`.
- `Mute Alert`: sends `value="action_mute_<incident_id>"` to `/webhook/slack-actions`.

The rollback endpoint is intentionally simulated. It logs:

```text
[EXECUTION] Successfully triggered automated GitHub Git Revert Action for commit X!
```

## Production Notes

- Use a real secret manager for OpenAI and Slack credentials.
- Place the API behind TLS and a reverse proxy or load balancer.
- Use `/` for liveness and readiness probes.
- Persist `data/` on a durable volume if incident history should survive redeploys.
- Configure Slack interactivity to point to `/webhook/slack-actions`.
- Replace the simulated rollback handler with a signed CI/CD workflow trigger before enabling real production rollbacks.

## License

Internal enterprise incident response tooling.
