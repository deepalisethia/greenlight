# Greenlight

**A production-style backend demonstrating clean service-layer architecture, REST API design, and AI integration via the Model Context Protocol (MCP).**

Greenlight is a content intake and review platform: it ingests creative submissions, runs them through an AI analysis pipeline, and maintains a character registry with bidirectional lookups between characters and the submissions they appear in. A REST API and an MCP server sit on top of the same service layer, so the same business logic is reachable by conventional HTTP clients and by AI agents invoking it as a tool — with no duplicated implementation between the two.

**Live demo:** [greenlight-265o.onrender.com/docs](https://greenlight-265o.onrender.com/docs) · **Health check:** [/health](https://greenlight-265o.onrender.com/health)

---

## Table of Contents

1. [Overview](#overview)
2. [API Preview](#api-preview)
3. [Why I Built This](#why-i-built-this)
4. [Key Features](#key-features)
5. [AI & MCP Integration](#ai--mcp-integration)
6. [Technical Architecture](#technical-architecture)
7. [Tech Stack](#tech-stack)
8. [API Endpoints](#api-endpoints)
9. [Running Locally](#running-locally)
10. [Tests](#tests)
11. [Engineering Focus](#engineering-focus)
12. [Future Enhancements](#future-enhancements)

---

## Overview

Production teams evaluating creative submissions need two things: a fast, consistent first read on incoming material, and a way to track which recurring characters or IP show up across a growing volume of submissions. Greenlight handles both.

Submissions are accepted asynchronously, deduplicated by content hash, and analyzed by an LLM against a fixed schema (themes, strengths, risks, target audience, and a `advance` / `needs_review` / `needs_revision` / `hold` recommendation). Characters are registered as persistent entities, independent of any single submission, and explicitly linked to the submissions they appear in — supporting lookup in either direction.

---

## API Preview

![Swagger UI](docs/swagger.png)

Interactive OpenAPI docs, generated automatically by FastAPI and available at `/docs` on any running instance.

---

## Why I Built This

Greenlight was built to work through the architectural decisions that come up when AI moves from "call an API" to a dependency the system is designed around: provider abstraction so the analysis backend is swappable, asynchronous processing so slow model calls never block a request thread, and exposing existing backend functionality to AI agents through MCP instead of building a second, parallel integration for them.

The goal was a backend that reads as production-oriented rather than demo-oriented — layered service boundaries, deduplication, pagination, health checks, structured logging, and test coverage. The parts of a system that don't show up in a feature list but determine whether it's maintainable.

---

## Key Features

- **REST API** — FastAPI service for submission intake, retrieval, and character management
- **MCP (Model Context Protocol) server** — exposes backend functionality as tools that AI agents can invoke directly. The MCP server and the REST API call into the same service layer rather than separate implementations, so a new client type is an additive integration point, not a fork of the business logic
- **Async, non-blocking analysis** — submissions return `202 Accepted` immediately; AI analysis runs in a background task and updates the record on completion
- **Character registry** — register named characters with franchise, aliases, visual traits, and reference asset URLs
- **Duplicate detection** — SHA-256 content hashing rejects duplicate submissions (case/whitespace-insensitive); character registration rejects duplicate name+franchise pairs, returning the existing record's ID instead of failing silently
- **Character ↔ submission matching** — explicit, confidence-scored links between characters and the submissions they appear in, queryable in both directions
- **Provider-abstracted AI analysis** — a live Claude provider and a keyword-based mock provider implement the same interface, selected at runtime with no code changes
- **Tiered model routing** — short content routed to a faster/cheaper model, longer content to a higher-reasoning model
- **SQLAlchemy ORM** — typed models, prefixed public IDs (`sub_<uuid>`, `char_<uuid>`) decoupled from internal integer primary keys
- **Automated test suite** — 41 tests (integration + unit), no external dependencies, sub-2-second run

---

## AI & MCP Integration

Greenlight's AI usage is deliberately scoped as an integration layer, not the product itself: the `AnalysisProvider` interface treats the LLM as one swappable backend behind a stable contract, and `client.messages.parse(output_format=AnalysisResult)` constrains Claude's output to a validated Pydantic schema so malformed or off-contract responses are caught at the boundary rather than stored.

The more distinctive piece is the **MCP (Model Context Protocol) server** (`app/mcp_server.py`), which exposes a `get_submission` tool that AI agents (Claude Desktop, Claude Code, or any MCP client) can call directly to retrieve a submission and its analysis — without the agent needing to construct HTTP requests or hold an API key. The MCP tool doesn't reimplement data access: it calls the same `get_submission_by_id()` function in `app/services/submission_service.py` that the REST route uses, so the REST API and the MCP interface can't drift apart on what "fetching a submission" means. New client types become additive integration points on a shared service layer, not parallel systems each maintaining their own database queries.

This reflects backend experience with AI systems beyond calling a chat completion endpoint: designing a service layer that's consumable by both conventional HTTP clients and agentic tool-calling clients, and treating "the model" as a bounded, replaceable dependency rather than the architecture.

---

## Technical Architecture

```mermaid
flowchart TB
    Client["REST Client"]
    Agent["AI Agent (Claude Desktop / Claude Code)"]

    subgraph API["FastAPI Application"]
        Routes["Routes\nsubmissions · characters · health"]
    end

    MCP["MCP Server\napp/mcp_server.py\n(tool: get_submission)"]

    subgraph Services["Service Layer"]
        SubSvc["submission_service.py"]
        CharSvc["character_service.py"]
        AnalysisSvc["analysis_service.py\n(tier routing)"]
    end

    subgraph Providers["AI Provider Layer"]
        Claude["ClaudeAnalysisProvider"]
        Mock["MockAnalysisProvider"]
    end

    DB[("SQLite / SQLAlchemy\nSubmission · Character · SubmissionCharacter")]

    Client --> Routes
    Agent --> MCP
    Routes --> SubSvc
    Routes --> CharSvc
    Routes --> AnalysisSvc
    MCP --> SubSvc
    AnalysisSvc --> Claude
    AnalysisSvc --> Mock
    SubSvc --> DB
    CharSvc --> DB
```

**Layering principle:** each layer owns exactly one concern — routes handle HTTP, services hold business logic, providers handle AI integration, models handle persistence. The REST API and MCP server are two entry points into the same service layer rather than two independent implementations.

```
app/
├── main.py                    # App factory, router registration
├── mcp_server.py               # MCP server — exposes get_submission as an agent tool
├── models.py                  # SQLAlchemy ORM: Submission, Character, SubmissionCharacter
├── schemas.py                 # Pydantic request/response contracts
├── database.py                # Engine, session factory, get_db dependency
├── routes/
│   ├── health.py
│   ├── submissions.py          # Intake, retrieval, deletion, character lookup
│   └── characters.py           # Registry + character↔submission matching
└── services/
    ├── analysis_service.py     # Tier routing, provider selection
    ├── providers.py            # AnalysisProvider ABC + Claude/Mock implementations
    ├── submission_service.py   # Shared lookup, reused by REST and MCP
    └── character_service.py    # Shared character queries

tests/
├── test_api.py                 # Integration tests, in-memory SQLite
└── test_units.py                # Unit tests: hashing, tier routing
```

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12 |
| API framework | FastAPI |
| ORM | SQLAlchemy |
| Validation | Pydantic |
| Database | SQLite (swappable via `DATABASE_URL`) |
| AI provider | Anthropic Claude (`messages.parse` for structured output) |
| Agent interface | MCP (`mcp[cli]`) |
| Testing | Pytest, FastAPI `TestClient` |
| Containerization | Docker |
| Deployment | Render |

---

## API Endpoints

### Submissions

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/submissions/` | Submit creative material for analysis (`202 Accepted`) |
| `GET` | `/submissions/` | List submissions (paginated: `limit`, `offset`) |
| `GET` | `/submissions/{submission_id}` | Retrieve a submission and its analysis |
| `GET` | `/submissions/{submission_id}/characters` | List characters matched to a submission |
| `DELETE` | `/submissions/{submission_id}` | Delete a submission (`204 No Content`) |

### Characters

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/characters/` | Register a character (`409` on duplicate name+franchise) |
| `GET` | `/characters/` | List registered characters |
| `POST` | `/characters/matches` | Link a character to a submission with an optional confidence score |
| `GET` | `/characters/{character_id}/submissions` | List submissions matched to a character |

### Health

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Database probe + active provider mode |

Full request/response schemas are available at `/docs` (Swagger UI) once the server is running.

---

## Running Locally

```bash
git clone <repo-url>
cd bigshot-takehome

python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env          # set ANTHROPIC_API_KEY if using PROVIDER_MODE=claude

uvicorn app.main:app --reload
```

- API: `http://127.0.0.1:8000`
- Docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/health`

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `APP_NAME` | `Greenlight` | Application name |
| `DATABASE_URL` | `sqlite:///./submissions.db` | SQLAlchemy connection string |
| `PROVIDER_MODE` | `mock` | `mock` or `claude` |
| `ANTHROPIC_API_KEY` | — | Required when `PROVIDER_MODE=claude` |

### Docker

```bash
docker build -t greenlight .
docker run -p 8000:8000 -e PROVIDER_MODE=mock greenlight
```

### MCP Server

```bash
./scripts/run_mcp_server.sh
# or
PYTHONPATH=. mcp run app/mcp_server.py:mcp
```

The server communicates over stdio and is meant to be launched by an MCP client (Claude Desktop, Claude Code, or the MCP Inspector), not accessed over HTTP.

---

## Tests

```bash
pytest tests/ -v
pytest tests/ --cov=app --cov-report=term-missing
```

41 tests across two files, running in under 2 seconds with no external dependencies (the Claude provider is never called in tests):

- **`tests/test_api.py`** — integration tests against an in-memory SQLite database via FastAPI's `TestClient`: submission intake, validation, deduplication, pagination, deletion, and character registration/matching.
- **`tests/test_units.py`** — unit tests for content hashing (`build_content_hash`) and tier-routing logic (`analyze_submission`).

---

## Engineering Focus

This project was built to demonstrate engineering practices that matter in production backend systems, not just a working feature set:

- **Layered architecture** — routes, services, providers, and models each own one concern, with dependencies flowing in one direction
- **Service-oriented design** — REST and MCP are two entry points into one service layer, not two codebases
- **Provider abstraction** — the AI backend is swappable behind a fixed interface; adding a model or vendor means implementing one class, with no changes to routes or schema
- **API design** — explicit status codes (`202` for async acceptance, `409` for conflicts, `404`/`422` for client errors), pagination, and typed request/response contracts
- **Asynchronous processing** — long-running AI calls run as background tasks so they never block the request thread
- **MCP integration** — backend functionality exposed to AI agents as tools, without duplicating business logic
- **Testability** — 41 tests, in-memory database, no external dependencies, sub-2-second run
- **Production orientation** — structured logging, health checks, Docker packaging, and a live cloud deployment

---

## Future Enhancements

| Enhancement | Value |
|---|---|
| Semantic character search | Fuzzy/embedding-based lookup in the character registry, replacing exact name/franchise matching |
| Automatic character matching | Detect characters during AI analysis instead of requiring a manual `POST /characters/matches` call |
| Semantic submission deduplication | Catch reworded duplicates via embedding similarity rather than exact content hashing |
| Background job queue | Replace `BackgroundTasks` with Celery + Redis for retries and task observability |
| Authentication | API key or JWT auth with per-user ownership |
| PostgreSQL migration | Write concurrency for production-scale load (`DATABASE_URL` swap, no code changes required) |
