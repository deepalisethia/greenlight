# Greenlight

**AI-assisted creative intake and review platform for evaluating submissions before they move further in the production pipeline.**

**Author:** Deepali Sethia

---

## Table of Contents

1. [Live Deployment](#live-deployment)
2. [Quick Start](#quick-start)
3. [Project Overview](#project-overview)
4. [Why Greenlight?](#why-greenlight)
5. [Architecture Overview](#architecture-overview)
6. [Key Design Decisions](#key-design-decisions)
7. [AI Integration Strategy](#ai-integration-strategy)
8. [API Endpoints](#api-endpoints)
9. [Submission Lifecycle](#submission-lifecycle)
10. [Duplicate Detection Strategy](#duplicate-detection-strategy)
11. [Processing Tiers](#processing-tiers)
12. [Testing Strategy](#testing-strategy)
13. [Local Development Setup](#local-development-setup)
14. [Docker Usage](#docker-usage)
15. [Render Deployment](#render-deployment)
16. [Example API Workflow](#example-api-workflow)
17. [Production Readiness Assessment](#production-readiness-assessment)
18. [Future Enhancements](#future-enhancements)
19. [Tradeoffs and Production Considerations](#tradeoffs-and-production-considerations)
20. [Lessons Learned](#lessons-learned)
21. [How AI Was Used During Development](#how-ai-was-used-during-development)
22. [Closing Thoughts](#closing-thoughts)

---

## Live Deployment

This project is a backend API and does not include a frontend application.

| Resource | URL |
|-----------|-----|
| API Base URL | https://greenlight-265o.onrender.com |
| Swagger UI | https://greenlight-265o.onrender.com/docs |
| Health Check | https://greenlight-265o.onrender.com/health |

> Note: The root endpoint (`/`) intentionally returns `404 Not Found` because no frontend interface is implemented.

---

## Quick Start

```bash
git clone <repo-url>
cd bigshot-takehome

python -m venv venv
source venv/bin/activate

pip install -r requirements.txt

cp .env.example .env

uvicorn app.main:app --reload
```

- API Docs: http://127.0.0.1:8000/docs
- Health Check: http://127.0.0.1:8000/health

---

## Project Overview

Greenlight is an AI-assisted creative intake and review platform that accepts creative submissions — loglines, script excerpts, briefs, and pitches — and returns structured AI-powered analysis to help a production team decide what to do next.

Each submission is analyzed across dimensions including themes, strengths, risks, target audience interpretation, and a concrete greenlight recommendation (`advance`, `needs_review`, `needs_revision`, or `hold`). The API is designed to fit into a broader creative review workflow, not to replace human judgment.

**Stack:** Python · FastAPI · SQLAlchemy · SQLite · Pydantic · Anthropic Claude API · Docker · Render · Pytest

### Swagger UI

![Swagger UI](docs/swagger.png)

---

## Why Greenlight?

Creative organizations often receive more ideas than reviewers can evaluate efficiently. Greenlight was designed to streamline the earliest stage of that process by providing structured AI-assisted analysis while preserving human decision-making.

The goal is not to replace creative review, but to help teams identify strengths, risks, opportunities, and next steps more consistently and at greater scale.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                        API Layer                        │
│   POST /submissions/   GET /submissions/   GET /{id}    │
│   DELETE /{id}         GET /health                      │
└───────────────────────────┬─────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────┐
│                     Route Handlers                      │
│  • Pydantic validation                                  │
│  • SHA-256 duplicate detection                          │
│  • Immediate 202 response                               │
│  • BackgroundTask dispatch                              │
└───────────────────────────┬─────────────────────────────┘
                            │  background
┌───────────────────────────▼─────────────────────────────┐
│                   Analysis Service                      │
│  • Tier routing (fast / rich)                           │
│  • Provider selection (PROVIDER_MODE)                   │
└──────────┬────────────────────────────────┬─────────────┘
           │                                │
┌──────────▼──────────┐       ┌─────────────▼────────────┐
│  ClaudeAnalysis     │       │  MockAnalysis             │
│  Provider           │       │  Provider                 │
│  Haiku / Sonnet     │       │  Keyword-based fallback   │
└──────────┬──────────┘       └─────────────┬─────────────┘
           └────────────────┬───────────────┘
                            │
┌───────────────────────────▼─────────────────────────────┐
│                    SQLite / SQLAlchemy                  │
│              Submission record updated                  │
│         status: processing → completed / failed         │
└─────────────────────────────────────────────────────────┘
```

One of the most significant design changes during development was evolving the analysis workflow from synchronous processing to asynchronous background execution after integrating a live LLM provider. This allowed the API to remain responsive even when analysis takes 10–20 seconds.

### Project Structure

```
app/
├── main.py                  # App factory, router registration
├── models.py                # SQLAlchemy ORM model
├── schemas.py               # Pydantic request/response schemas
├── database.py              # Engine, session factory, get_db dependency
├── routes/
│   ├── health.py            # GET /health
│   └── submissions.py       # All submission endpoints + run_analysis task
└── services/
    ├── analysis_service.py  # Tier routing, provider selection
    └── providers.py         # AnalysisProvider ABC, ClaudeAnalysisProvider, MockAnalysisProvider

tests/
├── test_api.py              # Integration tests (all endpoints, in-memory DB)
└── test_units.py            # Unit tests (build_content_hash, analyze_submission)
```

**Design principle:** each layer owns exactly one concern.

| Layer | Responsibility |
|---|---|
| Routes | HTTP — request parsing, response shaping, status codes |
| Services | Business logic — tier routing, provider selection |
| Providers | AI integration — model calls, prompt construction, output validation |
| Models | Persistence — ORM schema, column definitions |
| Schemas | Validation — Pydantic request/response contracts |

---

## Key Design Decisions

### 1. Provider Abstraction Layer

All analysis is routed through an `AnalysisProvider` abstract base class:

```python
class AnalysisProvider(ABC):
    name: str

    @abstractmethod
    def analyze(self, submission: dict) -> dict: ...
```

Both `ClaudeAnalysisProvider` and `MockAnalysisProvider` implement this interface. The active provider is selected at runtime via the `PROVIDER_MODE` environment variable. Adding support for a new model or provider requires implementing one class and setting one config value — no changes to the API layer, database schema, or test suite.

### 2. Asynchronous Background Processing

LLM inference can take 10–20 seconds for rich-tier submissions. Blocking the request thread for that duration limits concurrency and creates a poor client experience. Submissions are accepted immediately with `status=processing` and a `202 Accepted` response. Analysis runs as a FastAPI `BackgroundTask` and updates the record on completion or failure.

This is a deliberate scope decision. The current approach is sufficient for a low-to-moderate submission volume and requires no external infrastructure. The migration path to a proper job queue is documented in [Future Enhancements](#future-enhancements).

### 3. Structured Output via Pydantic

Claude analysis is requested using `client.messages.parse(output_format=AnalysisResult)`, which constrains the model's response to a validated Pydantic schema. This eliminates the need to prompt for JSON formatting and parse it manually, and ensures that any type mismatch or refusal is caught at the boundary rather than silently stored.

### 4. UUID Public Identifiers

The database uses an auto-increment integer primary key internally for join and index performance, while exposing a UUID `submission_id` externally. This prevents ID enumeration and keeps internal implementation details out of the public API.

---

## AI Integration Strategy

Greenlight uses a two-provider model:

| Provider | When Used | Models |
|---|---|---|
| `ClaudeAnalysisProvider` | `PROVIDER_MODE=claude` | Haiku (fast tier), Sonnet (rich tier) |
| `MockAnalysisProvider` | `PROVIDER_MODE=mock` (default) | None — keyword-based logic |

The mock provider was built first, deliberately. This allowed the full API, database schema, and business logic to be validated without any dependency on an external service or live credentials. Claude was integrated only after the core workflow, persistence layer, and API contract had been validated using the mock provider.

### Analysis Output Schema

Every analysis — mock or live — conforms to the same `AnalysisResult` Pydantic model:

```python
class AnalysisResult(BaseModel):
    content_classification: str
    themes: list[str]
    target_audience_interpretation: str
    strengths: list[str]
    opportunities: list[str]
    risks_or_ambiguities: list[str]
    recommended_next_actions: list[str]
    greenlight_recommendation: Literal["advance", "needs_review", "needs_revision", "hold"]
```

---

## API Endpoints

| Method | Endpoint | Description | Response |
|---|---|---|---|
| `POST` | `/submissions/` | Submit creative material for analysis | `202 Accepted` |
| `GET` | `/submissions/` | List all submissions (paginated) | `200 OK` |
| `GET` | `/submissions/{id}` | Retrieve a submission and its analysis | `200 OK` |
| `DELETE` | `/submissions/{id}` | Delete a submission | `204 No Content` |
| `GET` | `/health` | Service health check with DB probe | `200 OK` |

### Query Parameters — `GET /submissions/`

| Parameter | Type | Default | Constraints |
|---|---|---|---|
| `limit` | int | `20` | 1–100 |
| `offset` | int | `0` | ≥ 0 |

### POST /submissions/ — Request Body

```json
{
  "title": "The Last Algorithm",
  "content": "A researcher discovers her AI has become sentient the night before a Pentagon presentation...",
  "target_audience": "Adults 25–45 interested in technology and ethics",
  "content_type": "feature film logline",
  "metadata": {
    "tags": ["ai", "thriller", "ethics"],
    "campaign_goal": "Festival circuit, then streaming",
    "asset_urls": [],
    "source": "agency submission"
  }
}
```

### Health Check Response

```json
{
  "status": "healthy",
  "database": "ok",
  "provider_mode": "claude"
}
```

---

## Submission Lifecycle

```
POST /submissions/
       │
       ▼
  Pydantic validation
       │
       ▼
  SHA-256 duplicate check ──── duplicate found ──→  409 Conflict
       │
       ▼
  Write to DB (status=processing)
       │
       ├──→  202 Accepted  { submission_id, status: "processing" }
       │
       ▼  [BackgroundTask]
  analyze_submission()
       │
       ├── success → update DB (status=completed, analysis, tier, provider)
       └── failure → update DB (status=failed)

GET /submissions/{id}
       │
       ▼
  Returns current status:
  "processing"  →  client polls again
  "completed"   →  returns full analysis
  "failed"      →  analysis failed; submission record preserved
```

---

## Duplicate Detection Strategy

Incoming submissions are fingerprinted with a SHA-256 hash of the normalized title and content:

```python
def build_content_hash(title: str, content: str) -> str:
    normalized = f"{title.strip().lower()}:{content.strip().lower()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
```

Normalization strips whitespace and lowercases both fields, making detection case-insensitive and whitespace-insensitive. The hash is stored in a unique-indexed column, so duplicates are rejected at the database constraint level before any analysis is attempted.

Deleting a submission removes its hash, allowing the same content to be resubmitted cleanly.

**Current limitation:** this is exact-match deduplication. Two submissions describing the same concept with different wording will not be detected as duplicates. Semantic deduplication using embeddings is listed as a future enhancement.

---

## Processing Tiers

Content length determines the processing tier, which in turn determines which Claude model is used:

| Tier | Condition | Model | Characteristics |
|---|---|---|---|
| `fast` | content < 500 chars | `claude-haiku-4-5-20251001` | Low latency, cost-efficient |
| `rich` | content ≥ 500 chars | `claude-sonnet-4-6` | Higher reasoning quality, longer context |

The 500-character threshold routes loglines and short pitches through Haiku, and full excerpts, treatments, and detailed briefs through Sonnet. This threshold is a single constant and can be tuned without any structural changes.

---

## Testing Strategy

The test suite contains **38 tests** across two files, running in under 2 seconds with no external dependencies.

### Integration Tests — `tests/test_api.py`

Uses FastAPI's `TestClient` with a fresh in-memory SQLite database per test (via `StaticPool` to ensure all sessions share one connection) and a mocked `analyze_submission` function. Claude is never called during the test run.

| Area | Tests |
|---|---|
| Health | DB probe, provider_mode in response |
| `POST /submissions/` | 202 success, minimal payload, 409 duplicate, case-insensitive dedup |
| Validation | Missing title, content too short, title too long, too many tags (all 422) |
| `GET /submissions/` | Empty list, returns created, pagination limit, offset |
| Pagination bounds | limit > 100, negative offset (422) |
| `DELETE /submissions/{id}` | 204 success, removes from list, allows resubmit, 404 not found, double-delete |
| `GET /submissions/{id}` | Found with full analysis, 404 not found |

### Unit Tests — `tests/test_units.py`

| Area | What's pinned |
|---|---|
| `build_content_hash` | Determinism, case insensitivity, whitespace normalization, SHA-256 correctness |
| `analyze_submission` | Tier routing at boundary (499 vs 500), missing content key, provider selection per `PROVIDER_MODE`, return tuple shape |

### Coverage

```
app/routes/submissions.py        94%   (status=failed branch not triggered in tests by design)
app/services/analysis_service.py 100%
app/schemas.py                   100%
app/models.py                    100%
app/main.py                      100%
app/services/providers.py         23%   (ClaudeAnalysisProvider calls a live API; validated separately)
TOTAL                             75%
```

The `providers.py` gap is intentional. `ClaudeAnalysisProvider` is validated via `test_claude_provider.py` before `PROVIDER_MODE=claude` is activated in any environment.

### Latest Test Results

```
38 passed in 1.54s

Coverage: 75%

Core business logic:
  submissions.py          94%
  analysis_service.py    100%
  schemas.py             100%
  models.py              100%
```

---

## Local Development Setup

### Prerequisites

- Python 3.12+
- An Anthropic API key (only required when `PROVIDER_MODE=claude`)

### Steps

```bash
# 1. Clone and enter the project
git clone <repo-url>
cd bigshot-takehome

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env — set ANTHROPIC_API_KEY if using PROVIDER_MODE=claude

# 5. Start the server
uvicorn app.main:app --reload
```

The API will be available at `http://127.0.0.1:8000`.
Interactive docs: `http://127.0.0.1:8000/docs`

### Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `APP_NAME` | No | `Greenlight` | Application name |
| `DATABASE_URL` | No | `sqlite:///./submissions.db` | SQLAlchemy connection string |
| `PROVIDER_MODE` | No | `mock` | `mock` or `claude` |
| `ANTHROPIC_API_KEY` | When `PROVIDER_MODE=claude` | — | Anthropic API key |

### Running Tests

```bash
pytest tests/ -v
pytest tests/ --cov=app --cov-report=term-missing   # with coverage
```

---

## Docker Usage

```bash
# Build the image
docker build -t greenlight .

# Run with mock provider (no API key needed)
docker run -p 8000:8000 -e PROVIDER_MODE=mock greenlight

# Run with Claude provider
docker run -p 8000:8000 \
  -e PROVIDER_MODE=claude \
  -e ANTHROPIC_API_KEY=your_key_here \
  greenlight
```

The API will be available at `http://localhost:8000`.

> **Note:** SQLite is stored inside the container. For persistence across restarts, mount a volume:
> `-v $(pwd)/data:/app/data` and set `DATABASE_URL=sqlite:///./data/submissions.db`.

---

## Render Deployment

The Dockerfile is configured for Render's Docker-based deployment. Render injects a `$PORT` environment variable at runtime; the `CMD` reads it automatically:

```dockerfile
CMD sh -c "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"
```

### Steps

1. Push the repository to GitHub.
2. In the Render dashboard, create a new **Web Service** and connect the repo.
3. Set **Environment** to `Docker` — Render will build and run the Dockerfile automatically.
4. Add the following environment variables in the Render dashboard:

| Variable | Value |
|---|---|
| `PROVIDER_MODE` | `claude` (or `mock` to run without an API key) |
| `ANTHROPIC_API_KEY` | Your Anthropic API key (required when `PROVIDER_MODE=claude`) |

5. Deploy. Render assigns a public URL; the API will be available at `https://<your-service>.onrender.com`.
   - Docs: `https://<your-service>.onrender.com/docs`
   - Health check: `https://<your-service>.onrender.com/health`

> **SQLite persistence note:** Render's default filesystem is ephemeral — the SQLite database is lost on each deploy or restart. For durable storage, attach a Render **Persistent Disk**, mount it at `/app/data`, and set `DATABASE_URL=sqlite:///./data/submissions.db`. For production scale, migrate to a Render **PostgreSQL** instance and update `DATABASE_URL` accordingly — no other code changes are required.

---

## Example API Workflow

This sequence demonstrates the full async submission lifecycle.

### 1. Submit a logline

```bash
curl -X POST http://localhost:8000/submissions/ \
  -H "Content-Type: application/json" \
  -d '{
    "title": "The Last Algorithm",
    "content": "A brilliant AI researcher discovers her algorithm has become sentient the night before she is scheduled to present it to the Pentagon. Torn between scientific ambition and moral responsibility, she has 12 hours to decide whether to reveal what she knows — or bury it forever.",
    "target_audience": "Adults 25–45 interested in technology and ethics",
    "content_type": "feature film logline",
    "metadata": {
      "tags": ["ai", "thriller", "ethics"],
      "campaign_goal": "Festival circuit, then streaming"
    }
  }'
```

**Response — 202 Accepted (immediate)**
```json
{
  "submission_id": "835f6aca-317e-4171-be78-f32d5b7951f4",
  "status": "processing"
}
```

### 2. Poll for completion

```bash
curl http://localhost:8000/submissions/835f6aca-317e-4171-be78-f32d5b7951f4
```

**Response — 200 OK (once completed)**
```json
{
  "submission_id": "835f6aca-317e-4171-be78-f32d5b7951f4",
  "title": "The Last Algorithm",
  "status": "completed",
  "processing_tier": "rich",
  "provider_used": "claude/claude-sonnet-4-6",
  "analysis": {
    "content_classification": "Feature film logline — high-concept sci-fi thriller",
    "themes": ["AI sentience and moral status", "institutional power vs. individual conscience"],
    "strengths": ["12-hour countdown creates immediate structural tension", "..."],
    "opportunities": ["Develop the algorithm's perspective or voice", "..."],
    "risks_or_ambiguities": ["'Sentient' is philosophically loaded and must be defined in the script", "..."],
    "recommended_next_actions": ["Request the first 10–15 pages", "..."],
    "greenlight_recommendation": "needs_review"
  }
}
```

### 3. List all submissions

```bash
curl "http://localhost:8000/submissions/?limit=10&offset=0"
```

### 4. Delete a submission

```bash
curl -X DELETE http://localhost:8000/submissions/835f6aca-317e-4171-be78-f32d5b7951f4
# 204 No Content
```

---

## Production Readiness Assessment

| Area | Status |
|---|---|
| API Design | Complete |
| Testing | Complete |
| Dockerization | Complete |
| Render Deployment | Complete |
| Claude Integration | Complete |
| Authentication | Future Work |
| Distributed Jobs | Future Work |
| PostgreSQL | Future Work |
| Observability | Partial |

This project is intentionally optimized for clarity, maintainability, and demonstration value rather than production scale. The architecture is designed to support future expansion without requiring significant API changes.

---

## Future Enhancements

These represent natural next steps, not deferred work from this implementation.

| Enhancement | Value | Complexity |
|---|---|---|
| **Semantic duplicate detection** | Catch re-worded versions of the same concept using embedding similarity | Medium |
| **Human review workflows** | Allow reviewers to annotate, override, or escalate AI recommendations | High |
| **Review audit history** | Track every status change and reviewer action on a submission | Medium |
| **Multi-model routing** | Route by content type, budget, or quality requirement — not just length | Low |
| **PostgreSQL migration** | Required for write concurrency and production reliability | Low |
| **Background job queue** | Replace `BackgroundTasks` with Celery + Redis for retry logic and observability | Medium |
| **Authentication and authorization** | API key or JWT auth; per-user submission ownership | Medium |
| **Analytics dashboard** | Recommendation distribution, tier usage, processing latency over time | High |
| **Creative scoring and confidence metrics** | Per-dimension confidence scores alongside the recommendation | Medium |

---

## Tradeoffs and Production Considerations

### SQLite

SQLite was chosen for simplicity and zero-dependency local setup. It is appropriate for this project's scope. In production, SQLite's single-writer model becomes a bottleneck under concurrent write load. The `DATABASE_URL` environment variable is the only change required to migrate to PostgreSQL — SQLAlchemy abstracts the difference at the query level. Alembic would be added for schema versioning.

### FastAPI BackgroundTasks vs. Celery

`BackgroundTasks` runs the analysis function in the same process after the HTTP response is sent. This is sufficient for low-to-moderate submission volumes and requires no external infrastructure. The tradeoff: there is no retry mechanism, no visibility into queued work, and no guarantee of task completion if the process restarts mid-execution.

Celery + Redis addresses all three at the cost of operational complexity. The migration is low-risk because `run_analysis` is already a standalone function with no coupling to the request context.

### Polling vs. Webhooks

Clients poll `GET /submissions/{id}` to check for completion. Polling is simple to implement and reason about. The practical downside is unnecessary requests during the processing window. Webhooks or Server-Sent Events are the natural next step once a client application exists to receive them.

### Provider Architecture

Adding a new model or provider requires implementing `AnalysisProvider.analyze()` and setting a `PROVIDER_MODE` value. No changes to the API contract, database schema, or test suite are required.

---

## Lessons Learned

**1. Build the architecture before the AI integration.**
The mock provider was built first, deliberately. This made it possible to validate the full API design, database schema, duplicate detection, and submission workflow without any external dependency. When Claude was introduced, it became a configuration change rather than a system redesign.

**2. AI-generated code still requires engineering judgment.**
AI accelerated implementation, but architecture, tradeoff analysis, debugging, and final design decisions required deliberate evaluation: the duplicate detection strategy, the provider abstraction design, the tier routing threshold, and which improvements were worth implementing versus documenting as future work. The quality of the output reflected the quality of the decisions.

**3. Real AI integration changes system design.**
The mock provider responded instantly. Claude analysis took 10–20 seconds. That gap exposed a real architectural constraint: long-running AI calls should not block API requests. The system evolved from synchronous to asynchronous processing as a direct consequence of integrating a live model.

**4. Status lifecycles become meaningful once work is asynchronous.**
The `status` field existed as a placeholder early on. After introducing background processing, `processing`, `completed`, and `failed` became load-bearing parts of the API contract and a natural foundation for a future job queue — without changing the external interface.

**5. Testing uncovers architecture issues, not just bugs.**
Building the test suite surfaced a non-obvious issue: SQLite in-memory databases are scoped to a single connection. Querying from a different connection yields "no such table." The fix — `StaticPool` — required understanding SQLAlchemy connection pool behavior. The test infrastructure is more reliable as a result.

**6. Provider abstraction creates long-term flexibility.**
Separating the analysis engine behind a shared interface meant switching from mock to Claude required no changes to the API, the database, or the tests. The same design makes future model changes equally low-risk.

**7. Production readiness is often about operational concerns.**
The most durable improvements were not new endpoints. Pagination, health checks, Docker support, environment configuration, structured logging, error handling in the background task, and an automated test suite contributed more to production readiness than additional features would have.

**8. Simple solutions are often the right solutions.**
`BackgroundTasks` solved the async problem without introducing Celery, Redis, or a worker process. The right criterion was whether the solution addressed the actual problem at the current scale. Complexity should be earned.

**9. Building software is about tradeoffs.**
Every decision balanced simplicity, delivery time, maintainability, and future scalability. The goal was not to build the most complete system, but to build a clean, honest system and document the tradeoffs clearly.

**10. Understanding the business problem matters as much as the code.**
Greenlight is not a CRUD API. It is a creative review workflow. Duplicate detection, processing tiers, structured recommendations, and status lifecycle were each designed around how creative teams evaluate submissions — not around what was easiest to implement.

---

## How AI Was Used During Development

AI-assisted development tools were used throughout this project as engineering collaborators.

- **Architecture review** — the provider abstraction, schema design, and async processing approach were reviewed and refined through conversation before being implemented.
- **Code generation with evaluation** — generated implementations were reviewed, questioned, and sometimes rejected. The `StaticPool` fix, the `patch.dict("os.environ")` pattern in unit tests, and the `SessionLocal` injection in the background task fixture were outcomes of debugging sessions, not first-draft outputs.
- **Tradeoff analysis** — used to pressure-test decisions such as synchronous vs. asynchronous processing, mock-first development, and pagination strategy.
- **Test design** — test structure, coverage gaps, and edge cases were identified through discussion and implemented deliberately.

The engineering decisions — what to build, how it is structured, and what was deferred — reflect the author's judgment. AI accelerated execution; it did not replace design thinking.

AI was treated as a collaborator rather than an authority. Suggestions were evaluated, tested, and frequently modified before being incorporated into the final implementation.

---

## Closing Thoughts

Greenlight was designed as a practical exploration of how AI can assist, rather than replace, creative decision-making.

The project evolved significantly during development, particularly after integrating a live LLM and redesigning the workflow around asynchronous processing. While intentionally scoped as a take-home project, the architecture was built with future extensibility in mind and demonstrates how provider abstraction, structured outputs, and background processing can be combined into a maintainable AI-assisted workflow.

Greenlight evolved from a simple FastAPI prototype into a fully tested, containerized, AI-assisted backend service with a live cloud deployment.
