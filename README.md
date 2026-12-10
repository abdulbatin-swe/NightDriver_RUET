# NIGHT WATCH — BYTE CITY AI Hackathon (RUET CSE Fest 2K27)

## Overview

NIGHT WATCH is a real-time banking fraud detection and natural-language rule execution backend built for **Mission 01** of the **BYTE CITY AI Hackathon (RUET CSE Fest 2K27)**. It processes simulated banking nights over HTTP (`GET /health` and `POST /decide`) with isolated per-session state, strict `seq`-based out-of-order event ordering and gap timeouts, idempotency, banking ledger/hold/freeze/analyst-verdict mechanics, a deterministic English rule compiler, and history-based feature evaluation.

## Tech Stack & Open-Source Credits

- **Language & Runtime**: Python (`3.11+` compatible; containerized with `python:3.13-slim` in [Dockerfile](Dockerfile))
- **Open-Source Frameworks & Libraries** (from [requirements.txt](requirements.txt)):
  - **FastAPI** (`fastapi>=0.115.0,<1.0.0`) — HTTP routing, dependency injection, and OpenAPI/Swagger schema generation (built on Starlette)
  - **Uvicorn** (`uvicorn[standard]>=0.30.0,<1.0.0`) — ASGI web server
  - **Pydantic** (`pydantic>=2.9.0,<3.0.0`) — typed event/response models and OpenAPI JSON schema generation
  - **Pytest** (`pytest>=8.0.0,<9.0.0`) & **pytest-asyncio** (`pytest-asyncio>=0.24.0,<1.0.0`) — automated unit and async integration testing
  - **HTTPX** (`httpx>=0.27.0,<1.0.0`) — async HTTP test client and ASGI transport testing
- **Containerization & Hosting Tools**: Docker, Docker Compose, Git/GitHub, and Render (public HTTPS hosting)
- **Official Contest Materials Credited**: Problem Statement, Rule Language Specification, Participant Guidelines, and `Night_Watch_Night_0.json` practice dataset provided by Department of CSE, RUET (BYTE CITY AI Hackathon, RUET CSE Fest 2K27)

## AI Tools Used

- **AI Coding Assistant**: **Antigravity** (Google DeepMind's agentic AI coding assistant inside VS Code, powered by Google Gemini) was used to assist with specification analysis, code implementation, Swagger/OpenAPI schema integration, automated test writing, and compliance auditing.
- **Runtime Note**: The NIGHT WATCH backend service itself does **not** call any external AI/LLM APIs at runtime; natural-language rule compilation and evaluation execute deterministically in pure Python.

## Endpoints

- `GET /health` -> `200 {"status": "ok"}`
- `POST /decide` -> Accepts one event JSON object and synchronously returns the decision JSON (`200`), validation/ordering error (`400` / `409`), or rule compilation failure (`422`). Interactive Swagger documentation is served at `/docs` with OpenAPI schema at `/openapi.json`.

## Project Structure

```
app/
├── main.py                 # FastAPI app & lifespan
├── config.py               # Environment settings
├── api/
│   ├── routes.py           # GET /health, POST /decide
│   └── dependencies.py     # Request dependency injection
├── models/
│   ├── events.py           # 15 event types & enums
│   ├── responses.py        # Response builders
│   ├── rules.py            # Compiled rule AST & operators
│   └── session.py          # Isolated per-session state
├── core/
│   ├── validation.py       # Strict envelope, schema, and account validation
│   ├── idempotency.py      # Duplicate replay & PAYLOAD_MISMATCH checks
│   ├── event_ordering.py   # Per-session seq ordering, buffering & gap timeout
│   ├── session_manager.py  # Isolated session lifecycle
│   └── event_processor.py  # Top-level event orchestrator
├── banking/
│   ├── ledger.py           # 7-step decision pipeline (PS §10.2)
│   ├── balance_manager.py  # Integer balance arithmetic
│   ├── hold_manager.py     # Hold reservations & Dhaka-hour analyst capacity
│   ├── freeze_manager.py   # Permanent per-night account freezes
│   └── analyst.py          # ANALYST_VERDICT handling & confirmed fraud payees
├── rules/
│   ├── rule_conventions.py # RL §1.7 outcome & enum conventions
│   ├── parser.py           # Quote masking, outcome/stop extraction, value parsing
│   ├── condition_builder.py# Recursive condition parser & Keyword Table linker
│   ├── compiler.py         # Ruleset compiler & fallback builder
│   ├── operators.py        # Strict JSON operators (eq..is_missing)
│   ├── evaluator.py        # Priority/ID-ordered rule evaluator
│   └── rule_manager.py     # Live ruleset replacement
├── features/
│   ├── history_manager.py  # Seq-ordered night history & beneficiary tracking
│   ├── fact_resolver.py    # event.* and 8 built-in facts
│   ├── feature_registry.py # All 49 Keyword Table features
│   └── feature_engine.py   # Inclusive-window feature calculations
└── utils/
    ├── timestamps.py       # Strict +06:00 timestamp & Dhaka clock utilities
    ├── json_utils.py       # Canonical JSON & strict integer checks
    └── logging.py          # Structured stderr logging
```

## Run Locally

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Or via `run.py`:

```bash
python run.py
```

## Run Tests

```bash
pytest -v
```

## Deployment (Public HTTPS)

1. Push the repository to GitHub (ensure `Dockerfile`, `requirements.txt`, `run.py`, and `app/` are committed).
2. Deploy to any container/Python platform providing HTTPS (e.g., Render, Railway, Fly.io, Cloud Run):
   - **Build**: Docker (`Dockerfile`) or `pip install -r requirements.txt`
   - **Start command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` (or `python run.py`, which reads `PORT`)
   - **Health check path**: `/health`
3. Verify `GET https://<your-domain>/health` returns `{"status":"ok"}`.
