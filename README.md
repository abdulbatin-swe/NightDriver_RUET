 <div align="center">

# NIGHT WATCH

**A stateful, real-time banking fraud decision engine**

RUET CSE Fest 2K27 · BYTE CITY AI Hackathon

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?style=flat-square&logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-Validation-E92063?style=flat-square)
![Architecture](https://img.shields.io/badge/Architecture-Event_Driven-2563EB?style=flat-square)

*Interpret the rules. Preserve the state. Make the right decision, in the right order.*

[Overview](#overview) · [Architecture](#architecture) · [Getting started](#getting-started) · [API](#api-reference) · [Testing](#testing)

</div>

---

## Overview

NIGHT WATCH is a backend service that simulates a bank's overnight fraud-monitoring desk. It receives banking and security events over HTTP, evaluates configurable fraud policies, maintains session-specific banking state, and determines whether outgoing payments should be approved, held for review, or declined.

The challenge is not simply identifying suspicious transactions. Events may arrive out of order, requests may be delivered more than once, rules can change during an active session, and multiple sessions may operate independently. Every decision must reflect the correct event sequence, applicable policy, transaction history, and available account balance.

NIGHT WATCH approaches this problem as a deterministic event-processing engine connected to a stateful banking ledger. It uses a locally implemented natural-language rule compiler and does not require an external AI API or database.

## What the engine supports

| Capability | Implementation |
| --- | --- |
| Event processing | 15 supported banking and security event types |
| Natural-language rules | English rule compiler that converts policy text into structured conditions |
| Context-aware decisions | Built-in facts and history-derived features |
| Live policy changes | Ruleset compilation and controlled replacement |
| Ordered execution | Per-session asynchronous sequence coordination |
| Out-of-order handling | Pending-event buffering and configurable gap timeout |
| Idempotency | Canonical payload comparison and cached response replay |
| Banking state | Account balances, credits, debits, holds, and freezes |
| Analyst review | Verdict processing and hold management |
| Validation | Strict request validation and documented error responses |
| API documentation | FastAPI-generated Swagger UI and OpenAPI schema |

## Supported event types

The API recognizes the following 15 event types:

| Category | Event types |
| --- | --- |
| Session lifecycle | `SESSION_START`, `SESSION_END` |
| Customer and device security | `LOGIN`, `SIM_SWAP`, `DEVICE_CHANGE`, `PASSWORD_RESET` |
| Beneficiary management | `BENEFICIARY_ADD` |
| Money movement | `TRANSFER`, `MFS_CASHOUT`, `CARD_TXN`, `BILL_PAY` |
| Incoming funds | `SALARY_CREDIT`, `REMITTANCE_IN` |
| Policy and review | `RULES_UPDATE`, `ANALYST_VERDICT` |

## Architecture

```mermaid
flowchart TD
    A[HTTP Request] --> B[FastAPI Routes]
    B --> C[Request Validation]
    C --> D[Session Manager]
    D --> E[Idempotency Check]
    E --> F[Event Ordering Coordinator]
    F --> G{Event Type}
    G -->|SESSION_START / RULES_UPDATE| H[Rule Compiler]
    H --> I[Active Ruleset]
    G -->|Money Event| J[Banking Pipeline]
    G -->|Other Event| K[Event Processor]
    I --> L[Rule Evaluator]
    J --> M[Fact and History Resolver]
    M --> L
    L --> N[Decision Aggregation]
    N --> O[Ledger and Banking Effects]
    K --> P[Session History]
    O --> P
    P --> Q[Response Cache]
    Q --> R[HTTP Response]
```

Each session maintains independent state, including its accounts, active ruleset, event history, pending events, processed responses, holds, and freeze information.

### How a decision is made

The banking pipeline separates policy evaluation from banking-state changes:

1. Validate the incoming event and its required fields.
2. Resolve the corresponding session and check idempotency.
3. Coordinate the event according to its sequence number.
4. Process the event according to its type.
5. Resolve relevant built-in facts and historical features.
6. Evaluate applicable rules in deterministic priority order.
7. Apply the resulting decision and required banking effects.
8. Store the completed event and response for consistent replay.

The exact processing path depends on the event type. Incoming credits, outgoing payments, policy updates, and analyst verdicts follow their respective processing logic.

### Event ordering and idempotency

Every session has its own sequence coordinator. Events are processed in sequence order, while out-of-order events can be buffered until missing sequence numbers arrive or the configured gap timeout is reached.

Idempotency prevents repeated requests from applying the same banking effects multiple times.

- An identical retry can receive the previously stored response.
- A repeated sequence number with a different payload is rejected with `PAYLOAD_MISMATCH`.
- Events that violate sequence constraints are handled through the event-ordering layer.

### From natural language to executable rules

The rule compiler converts supported English policy descriptions into structured condition trees.

The rule engine supports nested Boolean expressions, including:

- `all`
- `any`
- `not`

Compiled rules are evaluated using supported operators and resolved facts. Rules are ordered deterministically using their configured priority and identifiers.

Ruleset updates are compiled before replacing the active ruleset. If compilation fails during an update, the previous active ruleset is preserved.

## Project structure

```text
NightDriver/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── api/
│   │   ├── routes.py
│   │   └── dependencies.py
│   ├── models/
│   │   ├── events.py
│   │   ├── responses.py
│   │   ├── rules.py
│   │   └── session.py
│   ├── core/
│   │   ├── validation.py
│   │   ├── idempotency.py
│   │   ├── event_ordering.py
│   │   ├── session_manager.py
│   │   └── event_processor.py
│   ├── banking/
│   │   ├── ledger.py
│   │   ├── balance_manager.py
│   │   ├── hold_manager.py
│   │   ├── freeze_manager.py
│   │   └── analyst.py
│   ├── rules/
│   │   ├── rule_conventions.py
│   │   ├── parser.py
│   │   ├── condition_builder.py
│   │   ├── compiler.py
│   │   ├── operators.py
│   │   ├── evaluator.py
│   │   └── rule_manager.py
│   ├── features/
│   │   ├── history_manager.py
│   │   ├── fact_resolver.py
│   │   ├── feature_registry.py
│   │   └── feature_engine.py
│   └── utils/
│       ├── timestamps.py
│       ├── json_utils.py
│       └── logging.py
├── docs/
├── tests/
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── run.py
├── README.md
├── Night_Watch_Night_0.json
├── Night_Watch_Problem_Statement.pdf
└── Night_Watch_Rule_Language.pdf
```

## Getting started

### Prerequisites

- Python 3.11 or newer
- pip
- Git

### Clone the repository

```bash
git clone https://github.com/abdulbatin-swe/NightDriver_RUET.git
cd NightDriver
```

### Create a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Configure environment variables

Create a local `.env` file based on `.env.example`.

```env
HOST=0.0.0.0
PORT=8000
LOG_LEVEL=INFO
DEFAULT_GAP_TIMEOUT_MS=1500
REQUEST_TIMEOUT_SAFETY_MS=7500
```

The application uses these settings to configure its server and event-processing behavior.

### Run the application

```bash
python run.py
```

The API will be available at:

```text
http://localhost:8000
```

Check the service health:

```bash
curl http://localhost:8000/health
```

On Windows PowerShell, use `curl.exe` if `curl` is aliased to another command.

## API reference

NIGHT WATCH exposes a REST API through FastAPI.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Check service health |
| `POST` | `/decide` | Submit an event for processing and receive a decision or acknowledgement |
| `GET` | `/docs` | Interactive Swagger API documentation |
| `GET` | `/openapi.json` | OpenAPI specification |

### Interactive API documentation

Once the server is running, open:

```text
http://localhost:8000/docs
```

The Swagger interface provides:

- Request schemas for supported event types
- Event-specific validation information
- Example request structures
- Interactive endpoint testing
- Response schemas and HTTP status information

The `/decide` endpoint uses a discriminated event schema so that the event type determines the corresponding request model.

### Event processing

Events are submitted to:

```http
POST /decide
Content-Type: application/json
```

Each request is validated against its event-specific schema. The payload must contain the fields required for that event type, including session and sequence information where applicable.

For the exact request format, use the examples and schemas exposed by the running Swagger documentation. This ensures that requests follow the current implementation rather than an outdated example.

### Error handling

The API uses structured error responses for malformed requests, invalid fields, session and account errors, sequence conflicts, idempotency conflicts, and rule compilation failures.

| Status | General meaning |
| --- | --- |
| `400` | Invalid request or event data |
| `404` | Resource not found, where applicable |
| `409` | Sequence or idempotency conflict |
| `422` | Rule compilation or semantic processing failure, where applicable |

The precise error code and response body depend on the validation or processing failure.

## Testing

Run the automated test suite:

```bash
pytest -v
```

The project uses:

- Pytest
- pytest-asyncio
- HTTPX

The tests cover core event processing, request validation, session behavior, ordering, idempotency, rules, banking operations, and API integration.

### Verified development checkpoint

The previous automated audit reported the following results:

| Check | Result |
| --- | --- |
| Automated tests | 33 passed, 0 failed |
| Supported event types | All 15 tested end-to-end |
| Health endpoint | Verified |
| Swagger documentation | Verified |
| OpenAPI schema | Verified |
| Live `/decide` endpoint | Verified |

These are reported development-audit results, not a guarantee of hidden evaluation results.

## Technology stack

| Technology | Role |
| --- | --- |
| Python | Core application language |
| FastAPI | HTTP API framework |
| Pydantic | Request and data validation |
| Uvicorn | ASGI application server |
| Pytest | Automated testing |
| pytest-asyncio | Asynchronous test support |
| HTTPX | HTTP client and API integration testing |
| Docker | Containerized runtime |
| Docker Compose | Local container orchestration |
| Git and GitHub | Version control and source hosting |
| Render | Application deployment |

## Docker deployment

Build the container image:

```bash
docker build -t night-watch .
```

Run the container:

```bash
docker run -p 8000:8000 night-watch
```

Alternatively, use Docker Compose:

```bash
docker compose up --build
```

Stop the services:

```bash
docker compose down
```

## Deployment and limitations

The project is deployed at:

**Production API:** https://nightdriver-ruet.onrender.com

**API documentation:** https://nightdriver-ruet.onrender.com/docs

NIGHT WATCH currently maintains session state in memory. This means:

- A process restart loses active session state.
- Separate application instances do not automatically share session data.
- A single persistent instance is appropriate for the current in-memory architecture.

For production environments requiring durable sessions or multiple replicas, a shared persistent storage and coordination layer would be necessary.

The rule compiler is designed around the supported rule-language conventions. Unsupported or ambiguous policy wording may result in a compilation failure rather than an assumed interpretation.

## Design decisions

- **Deterministic rule execution.** Policy evaluation happens locally without runtime external AI calls.
- **Session isolation.** Each session maintains its own state and processing sequence.
- **Idempotent event handling.** Repeated requests do not silently duplicate accepted banking effects.
- **Ordered processing.** Sequence coordination preserves the intended order of session events.
- **Atomic ruleset replacement.** A failed policy update does not replace the previously active ruleset.
- **Explicit banking state.** Ledger, balance, hold, and freeze operations are handled by dedicated modules.
- **Strict validation.** Invalid event payloads are rejected instead of being silently interpreted.

## Acknowledgements

Developed for **BYTE CITY AI Hackathon — RUET CSE Fest 2K27**.

The project uses the organizer-provided problem statement, rule-language specification, and practice event data as its challenge references.

## AI tools disclosure

AI-assisted development and review tools were used during the project, including:

- **Google Antigravity** — coding assistance, implementation support, and code review.
- **ChatGPT** — planning, debugging discussions, documentation drafting, and technical review.

The application does not call an external AI or LLM API during runtime. Event processing, rule compilation, and decision evaluation are implemented within the application.

## License

No separate open-source license is currently declared in this repository. All rights and permissions should be interpreted according to the repository's actual license status.

---

<div align="center">

**Built for BYTE CITY — RUET CSE Fest 2K27**

A backend focused on correctness, reproducibility, and predictable behavior under concurrent event delivery.

</div>