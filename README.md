# NIGHT WATCH — BYTE CITY AI Hackathon (RUET CSE Fest 2K27)

Real-time fraud detection and natural-language rule execution backend built with FastAPI, Pydantic, and Python 3.11+.

## Endpoints

- `GET /health` -> `200 {"status": "ok"}`
- `POST /decide` -> Accepts one event JSON object and synchronously returns the decision JSON (`200`), validation/ordering error (`400` / `409`), or rule compilation failure (`422`).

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
