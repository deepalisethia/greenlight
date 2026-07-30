# Greenlight

**AI-assisted creative intake, analysis, and character identity platform for evaluating submissions before they move further in the production pipeline.**

**Author:** Deepali Sethia

---

## Table of Contents

1. [Live Deployment](#live-deployment)
2. [Quick Start](#quick-start)
3. [Project Overview](#project-overview)
4. [Architecture Evolution](#architecture-evolution)
5. [Architecture Overview](#architecture-overview)
6. [Database Models](#database-models)
7. [Features](#features)
8. [Key Design Decisions](#key-design-decisions)
9. [AI Integration Strategy](#ai-integration-strategy)
10. [API Endpoints](#api-endpoints)
11. [Submission Lifecycle](#submission-lifecycle)
12. [Duplicate Detection Strategy](#duplicate-detection-strategy)
13. [Processing Tiers](#processing-tiers)
14. [MCP Integration](#mcp-integration)
15. [Testing Strategy](#testing-strategy)
16. [Local Development Setup](#local-development-setup)
17. [Docker Usage](#docker-usage)
18. [Render Deployment](#render-deployment)
19. [Example API Workflow](#example-api-workflow)
20. [Production Readiness Assessment](#production-readiness-assessment)
21. [Future Enhancements](#future-enhancements)
22. [Tradeoffs and Production Considerations](#tradeoffs-and-production-considerations)
23. [Lessons Learned](#lessons-learned)
24. [How AI Was Used During Development](#how-ai-was-used-during-development)
25. [Closing Thoughts](#closing-thoughts)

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

Each submission is analyzed across dimensions including themes, strengths, risks, target audience interpretation, and a concrete greenlight recommendation (`advance`, `needs_review`, `needs_revision`, or `hold`).

Greenlight was later extended with a **Character Registry and Identity Mapping layer** inspired by real-world content discovery and media asset management use cases. Characters can be registered as first-class entities and linked to one or more submissions, enabling bidirectional lookup between content and character identities. This supports use cases such as tracking which submissions feature a known IP character, or discovering all characters associated with a given piece of content.

**Stack:** Python · FastAPI · SQLAlchemy · SQLite · Pydantic · Anthropic Claude API · Docker · Render · Pytest

### Swagger UI

![Swagger UI](docs/swagger.png)

---

## Architecture Evolution

Greenlight began as an AI-assisted submission intake and analysis platform.

As the system matured, it became clear that creative teams often need to reason about recurring identities that exist independently of any single submission. To support this workflow, Greenlight was extended with a Character Registry and Identity Mapping layer.

This evolution transformed the system from a submission analysis tool into a content discovery platform capable of linking creative assets to persistent character identities.

The resulting architecture supports:

- Character registration
- Character-to-submission relationships
- Bidirectional content discovery
- Confidence-based identity matching

This foundation also enables future capabilities such as automatic character recognition, vector similarity search, and franchise-level content analytics.

---

## Architecture Overview

Greenlight is organized into four functional layers:

```
┌─────────────────────────────────────────────────────────────────┐
│                      Submission Intake Layer                    │
│  POST /submissions/   GET /submissions/   GET /submissions/{id} │
│  DELETE /submissions/{id}                                       │
│  • Pydantic validation  • SHA-256 deduplication                 │
│  • 202 Accepted + BackgroundTask dispatch                       │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│                       AI Analysis Layer                         │
│  • Tier routing (fast / rich) based on content length           │
│  • Provider selection via PROVIDER_MODE env var                 │
│  • ClaudeAnalysisProvider  or  MockAnalysisProvider             │
│  • Structured output via Pydantic + client.messages.parse()     │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│                     Character Registry Layer                    │
│  POST /characters/   GET /characters/                           │
│  • Register named characters with metadata and aliases          │
│  • Duplicate protection (name + franchise uniqueness)           │
│  • Prefixed IDs: char_<uuid>                                    │
└───────────────────────────────┬─────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────┐
│                     Character Matching Layer                     │
│  POST /characters/matches                                       │
│  GET  /characters/{character_id}/submissions                    │
│  GET  /submissions/{submission_id}/characters                   │
│  • SubmissionCharacter junction with confidence score           │
│  • Bidirectional lookup: character → submissions, submission →  │
│    characters                                                   │
└─────────────────────────────────────────────────────────────────┘
```

```
Submission
    ↓
AI Analysis
    ↓
SubmissionCharacter
    ↓
Character Registry
```

### Project Structure

```
app/
├── main.py                     # App factory, router registration
├── mcp_server.py                # MCP server entry point (see MCP Integration)
├── models.py                   # SQLAlchemy ORM models (Submission, Character, SubmissionCharacter)
├── schemas.py                  # Pydantic request/response schemas
├── database.py                 # Engine, session factory, get_db dependency
├── routes/
│   ├── health.py               # GET /health
│   ├── submissions.py          # Submission endpoints + character lookup
│   └── characters.py           # Character registry + matching endpoints
└── services/
    ├── analysis_service.py      # Tier routing, provider selection
    ├── providers.py             # AnalysisProvider ABC, ClaudeAnalysisProvider, MockAnalysisProvider
    └── submission_service.py    # Shared submission lookup, reused by REST routes and the MCP server

scripts/
└── run_mcp_server.sh           # Launches the MCP server with the correct project path

tests/
├── test_api.py                 # Integration tests (all endpoints, in-memory DB)
└── test_units.py               # Unit tests (build_content_hash, analyze_submission)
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

## Database Models

### Submission

Represents an incoming creative work submitted for analysis.

| Column | Type | Notes |
|---|---|---|
| `id` | Integer | Internal primary key |
| `submission_id` | String | Public identifier, prefixed `sub_<uuid>` |
| `title` | String | Required |
| `content` | Text | Required, 20–10,000 characters |
| `target_audience` | String | Optional |
| `content_type` | String | Optional |
| `content_hash` | String | SHA-256 of normalized title + content; enforces deduplication |
| `metadata_json` | JSON | Tags, campaign goal, asset URLs, source |
| `analysis_json` | JSON | Structured AI analysis result |
| `processing_tier` | String | `fast` or `rich` |
| `provider_used` | String | e.g. `claude/claude-sonnet-4-6` |
| `status` | String | `processing` → `completed` or `failed` |
| `created_at` | DateTime | Server-set timestamp |

### Character

A named character registered in the system, typically representing a known IP or recurring creative identity.

| Column | Type | Notes |
|---|---|---|
| `id` | Integer | Internal primary key |
| `character_id` | String | Public identifier, prefixed `char_<uuid>` |
| `name` | String | Required; indexed for lookup |
| `franchise` | String | Optional; used as part of the uniqueness check |
| `description` | Text | Optional free-text description |
| `aliases` | JSON | Alternative names or identifiers |
| `visual_traits` | JSON | Descriptive traits for future matching |
| `reference_asset_urls` | JSON | URLs to reference images or assets |
| `created_at` | DateTime | Server-set timestamp |

Duplicate protection is enforced at the application layer: registering a character with the same `name` and `franchise` returns `409 Conflict` with the existing `character_id`.

### SubmissionCharacter

Junction table linking `Submission` and `Character`. Each row asserts that a character appears in — or is otherwise associated with — a submission.

| Column | Type | Notes |
|---|---|---|
| `id` | Integer | Internal primary key |
| `submission_id` | String | Foreign key → `submissions.submission_id` |
| `character_id` | String | Foreign key → `characters.character_id` |
| `confidence_score` | Integer | Optional, 0–100 |
| `match_reason` | Text | Optional human or model-generated explanation |
| `created_at` | DateTime | Server-set timestamp |

A (submission_id, character_id) pair is unique: re-linking the same pair returns `409 Conflict`. Enriched queries join through this table to return full submission or character metadata alongside match context.

---

## Features

- **Async Submission Processing** — submissions are accepted immediately with `202 Accepted`; AI analysis runs in a background task
- **AI-Powered Analysis** — structured multi-dimension analysis including themes, strengths, risks, target audience, and a greenlight recommendation
- **Processing Tiers** — routes loglines through Haiku (fast) and longer content through Sonnet (rich) based on content length
- **Provider Abstraction** — live Claude provider or keyword-based mock, switchable via environment variable; no code changes required
- **Submission Deduplication** — SHA-256 hash of normalized title and content; case- and whitespace-insensitive
- **Character Registry** — register named characters with aliases, visual traits, franchise affiliation, and reference asset URLs
- **Duplicate Character Protection** — registering a character with the same name and franchise returns `409 Conflict` with the existing ID
- **Character-to-Submission Matching** — explicitly link a character to a submission with an optional confidence score and match reason
- **Submission-to-Character Lookup** — retrieve all characters associated with a given submission, enriched with match metadata
- **Character-to-Submission Lookup** — retrieve all submissions associated with a given character, enriched with match metadata
- **Prefixed Public IDs** — `sub_<uuid>` for submissions, `char_<uuid>` for characters; prevents ID enumeration and namespace collisions
- **Paginated List Endpoints** — configurable `limit` and `offset` on submission listings
- **Health Check** — database probe with provider mode in response
- **Structured Logging** — structured log lines at intake, completion, failure, and deletion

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

This is a deliberate scope decision. The current approach is sufficient for low-to-moderate submission volume and requires no external infrastructure. The migration path to a proper job queue is documented in [Future Enhancements](#future-enhancements).

### 3. Structured Output via Pydantic

Claude analysis is requested using `client.messages.parse(output_format=AnalysisResult)`, which constrains the model's response to a validated Pydantic schema. This eliminates the need to prompt for JSON formatting and parse it manually, and ensures that any type mismatch or refusal is caught at the boundary rather than silently stored.

### 4. Prefixed Public Identifiers

The database uses auto-increment integer primary keys internally for join and index performance, while exposing prefixed UUIDs externally: `sub_<uuid>` for submissions and `char_<uuid>` for characters. This prevents ID enumeration, eliminates namespace collisions between entity types, and makes IDs human-readable in logs and API responses.

### 5. Character and Submission as Separate Entities

Characters and submissions model fundamentally different things. A submission is a piece of creative content submitted for evaluation — it is ephemeral, time-bound, and tied to a specific analysis run. A character is a persistent identity that exists independently of any submission and may appear across many of them.

Keeping them separate ensures that character records can be managed, updated, and searched without coupling them to the lifecycle or schema of submissions. It also enables the character registry to grow independently as a source of truth for known creative identities.

### 6. SubmissionCharacter as a Junction Table

A submission can reference many characters, and a character can appear in many submissions. This is a many-to-many relationship that requires a dedicated junction table. `SubmissionCharacter` carries match-specific data — `confidence_score` and `match_reason` — that belongs to the association itself, not to either entity. A direct foreign key on either table would lose this context and preclude the multi-character-per-submission model.

### 7. Duplicate Protection on Characters

Registering the same character twice — same name and franchise — produces a `409 Conflict` response containing the existing `character_id`. This is preferable to silently creating duplicates, which would cause character-to-submission queries to return inconsistent or split results. The check is at the application layer rather than a database unique constraint to allow for a richer conflict response body.

### 8. Bidirectional Lookup

Content discovery workflows benefit from traversal in both directions. Given a known character (e.g., searching the registry for "Mocha"), a producer needs to find all submissions featuring that character. Given a submission under review, a producer needs to know which registered characters appear in it. Both queries are supported as first-class endpoints and return enriched results, not just IDs.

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

### Submission Endpoints

| Method | Endpoint | Description | Response |
|---|---|---|---|
| `POST` | `/submissions/` | Submit creative material for analysis | `202 Accepted` |
| `GET` | `/submissions/` | List all submissions (paginated) | `200 OK` |
| `GET` | `/submissions/{submission_id}` | Retrieve a submission and its analysis | `200 OK` |
| `GET` | `/submissions/{submission_id}/characters` | List characters matched to a submission | `200 OK` |
| `DELETE` | `/submissions/{submission_id}` | Delete a submission | `204 No Content` |

### Character Endpoints

| Method | Endpoint | Description | Response |
|---|---|---|---|
| `POST` | `/characters/` | Register a new character | `200 OK` |
| `GET` | `/characters/` | List all registered characters | `200 OK` |
| `POST` | `/characters/matches` | Link a character to a submission | `200 OK` |
| `GET` | `/characters/{character_id}/submissions` | List submissions matched to a character | `200 OK` |

### Health

| Method | Endpoint | Description | Response |
|---|---|---|---|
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

### POST /characters/ — Request Body

```json
{
  "name": "Mocha",
  "franchise": "Brew & Crew",
  "description": "A fast-talking espresso-fueled investigator with a nose for trouble.",
  "aliases": ["The Barista", "Mocha Joe"],
  "visual_traits": ["brown fur", "apron", "oversized coffee cup"],
  "reference_asset_urls": []
}
```

### POST /characters/matches — Request Body

```json
{
  "submission_id": "sub_835f6aca-317e-4171-be78-f32d5b7951f4",
  "character_id": "char_a1b2c3d4-...",
  "confidence_score": 92,
  "match_reason": "Protagonist matches Mocha's description and franchise setting"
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
       ├──→  202 Accepted  { submission_id: "sub_...", status: "processing" }
       │
       ▼  [BackgroundTask]
  analyze_submission()
       │
       ├── success → update DB (status=completed, analysis, tier, provider)
       └── failure → update DB (status=failed)

GET /submissions/{submission_id}
       │
       ▼
  Returns current status:
  "processing"  →  client polls again
  "completed"   →  returns full analysis
  "failed"      →  analysis failed; submission record preserved
```

---

## Duplicate Detection Strategy

### Submission Deduplication

Incoming submissions are fingerprinted with a SHA-256 hash of the normalized title and content:

```python
def build_content_hash(title: str, content: str) -> str:
    normalized = f"{title.strip().lower()}:{content.strip().lower()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
```

Normalization strips whitespace and lowercases both fields, making detection case-insensitive and whitespace-insensitive. The hash is stored in a unique-indexed column, so duplicates are rejected before any analysis is attempted. Deleting a submission removes its hash, allowing the same content to be resubmitted cleanly.

**Current limitation:** this is exact-match deduplication. Two submissions describing the same concept with different wording will not be detected as duplicates. Semantic deduplication using embeddings is listed as a future enhancement.

### Character Deduplication

Character registration checks for an existing record with the same `name` and `franchise` combination. If found, the API returns `409 Conflict` with the existing `character_id` rather than creating a duplicate entry. This keeps the registry authoritative and prevents split results in character-to-submission queries.

---

## Processing Tiers

Content length determines the processing tier, which in turn determines which Claude model is used:

| Tier | Condition | Model | Characteristics |
|---|---|---|---|
| `fast` | content < 500 chars | `claude-haiku-4-5-20251001` | Low latency, cost-efficient |
| `rich` | content ≥ 500 chars | `claude-sonnet-4-6` | Higher reasoning quality, longer context |

The 500-character threshold routes loglines and short pitches through Haiku, and full excerpts, treatments, and detailed briefs through Sonnet. This threshold is a single constant and can be tuned without any structural changes.

---

## MCP Integration

Greenlight exposes a Model Context Protocol (MCP) server alongside the REST API. MCP lets AI assistants and agentic tools (Claude Desktop, Claude Code, and other MCP clients) query Greenlight submission data directly through a structured tool call, instead of the client having to construct and parse raw HTTP requests. This makes Greenlight submission data usable inside an agent's reasoning loop — e.g., an assistant can pull a submission's analysis into a conversation on request — without exposing a REST client or API key handling to the model.

MCP was added so Greenlight's existing business capabilities can be reached through an AI-native interface, not just REST, without standing up a second, parallel implementation to do it. The MCP server calls into the same service layer as the REST API rather than duplicating business logic against the database directly. This keeps the two interfaces from drifting apart over time and reflects a broader architectural pattern worth demonstrating: new client types — REST, MCP, and potentially others later — are additive integration points on top of one source of truth, not separate systems that each need their own data-access logic.

### Available Tool

| Tool | Arguments | Returns |
|---|---|---|
| `get_submission` | `submission_id: str` | `submission_id`, `title`, `content`, `target_audience`, `content_type`, `metadata`, `analysis`, `processing_tier`, `provider_used`, `status`, `created_at` |

This mirrors the data returned by `GET /submissions/{submission_id}` — the MCP tool is a read-only lookup, not a separate data model.

### Architecture

The REST route and the MCP tool do not duplicate database access. Both call the same function in the service layer:

```
┌──────────────────────────┐        ┌───────────────────────────┐
│   REST API                │        │   MCP Server               │
│   GET /submissions/{id}   │        │   tool: get_submission      │
│   (app/routes/            │        │   (app/mcp_server.py)       │
│    submissions.py)        │        │                             │
└─────────────┬─────────────┘        └──────────────┬──────────────┘
              │                                     │
              └───────────────────┬─────────────────┘
                                  ▼
              app/services/submission_service.py
                       get_submission_by_id()
                                  │
                                  ▼
                     SQLAlchemy Session → SQLite
```

### Setup

The MCP Python SDK (`mcp[cli]`) is already listed in `requirements.txt`, so no separate install step is needed beyond the existing [Local Development Setup](#local-development-setup):

```bash
pip install -r requirements.txt
```

### Running the MCP Server

Two equivalent ways to start it, depending on context:

```bash
# Using the MCP CLI dev runner (useful with mcp dev / inspector tooling)
PYTHONPATH=. mcp run app/mcp_server.py:mcp
```

```bash
# Using the project's launch script (sets PYTHONPATH and runs via the venv)
./scripts/run_mcp_server.sh
```

The server communicates over stdio, so it's designed to be launched by an MCP client (or the Inspector CLI below) rather than accessed directly over HTTP.

### Listing Available Tools (MCP Inspector CLI)

```bash
npx -y @modelcontextprotocol/inspector --cli \
  /absolute/path/to/greenlight/scripts/run_mcp_server.sh \
  --method tools/list
```

### Calling `get_submission`

```bash
npx -y @modelcontextprotocol/inspector --cli \
  /absolute/path/to/greenlight/scripts/run_mcp_server.sh \
  --method tools/call \
  --tool-name get_submission \
  --tool-arg submission_id=<submission_id>
```

> **Note:** `<submission_id>` must already exist in the database — create one first via `POST /submissions/` (see [Example API Workflow](#example-api-workflow)) and use the `sub_<uuid>` value returned in the response. Calling the tool with an unknown ID raises an error rather than returning an empty result.

### Why the Shared Service Layer Matters

`get_submission_by_id()` in `app/services/submission_service.py` is the single place that knows how to fetch a submission from the database. Both `app/routes/submissions.py` and `app/mcp_server.py` call into it rather than each running their own query. This means:

- Submission lookup was extracted out of the route layer and into `submission_service.py` specifically so both the REST API and the MCP server could reuse the exact same implementation, rather than each maintaining its own query against the database.
- Submission lookup behavior (and any future change to it — soft deletes, access control, caching) only needs to be implemented once.
- The REST API and the MCP tool can never drift out of sync on what "fetching a submission" means.

This was verified end to end using the MCP Inspector CLI (`tools/list` and `tools/call`), and the existing test suite (38 tests) passes unchanged, since no REST behavior or service logic was modified.

### Current Limitations

- Only one tool is exposed today, `get_submission`, and it is read-only — there are no MCP tools yet for creating, listing, deleting, or triggering analysis on submissions.
- The server runs over stdio for local/agent-launched use; it is not deployed as a networked service alongside the REST API.
- There is no authentication on the MCP server itself — it inherits whatever trust boundary the launching client provides.
- MCP tool behavior has been verified manually via the MCP Inspector CLI; there is no automated test coverage for `app/mcp_server.py` yet.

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
app/main.py                      100%
app/schemas.py                   100%
app/services/analysis_service.py 100%
app/models.py                     98%
app/routes/health.py              86%
app/routes/submissions.py         81%   (character lookup + status=failed branch not in integration suite)
app/database.py                   71%
app/routes/characters.py          23%   (character routes not yet in integration suite)
app/services/providers.py         23%   (ClaudeAnalysisProvider calls a live API; validated separately)
TOTAL                             68%
```

The `providers.py` gap is intentional — `ClaudeAnalysisProvider` is validated via `test_claude_provider.py` before `PROVIDER_MODE=claude` is activated in any environment. The `characters.py` gap reflects that character registry and matching endpoints were added after the integration test suite was written; adding coverage there is a near-term priority.

### Latest Test Results

```
38 passed in 1.65s

Coverage: 68%

Core business logic:
  main.py                 100%
  schemas.py              100%
  analysis_service.py     100%
  models.py                98%
  submissions.py           81%
  characters.py            23%   (integration tests pending)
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

This sequence demonstrates the full submission lifecycle followed by character registration and bidirectional lookup.

### 1. Register a character

```bash
curl -X POST http://localhost:8000/characters/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Mocha",
    "franchise": "Brew & Crew",
    "description": "A fast-talking espresso-fueled investigator with a nose for trouble.",
    "aliases": ["The Barista", "Mocha Joe"],
    "visual_traits": ["brown fur", "apron", "oversized coffee cup"],
    "reference_asset_urls": []
  }'
```

**Response — 200 OK**
```json
{
  "character_id": "char_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "name": "Mocha",
  "franchise": "Brew & Crew"
}
```

### 2. Submit a logline

```bash
curl -X POST http://localhost:8000/submissions/ \
  -H "Content-Type: application/json" \
  -d '{
    "title": "The Last Roast",
    "content": "When Mocha, a caffeine-fueled detective from the Brew & Crew universe, uncovers a conspiracy threatening the world'\''s coffee supply, she has 24 hours to expose the truth — or watch civilization crumble one empty cup at a time.",
    "target_audience": "Adults 18–35 who enjoy animated comedies",
    "content_type": "feature film logline",
    "metadata": {
      "tags": ["animation", "comedy", "Brew & Crew"],
      "campaign_goal": "Streaming debut"
    }
  }'
```

**Response — 202 Accepted (immediate)**
```json
{
  "submission_id": "sub_835f6aca-317e-4171-be78-f32d5b7951f4",
  "status": "processing"
}
```

### 3. Poll for analysis completion

```bash
curl http://localhost:8000/submissions/sub_835f6aca-317e-4171-be78-f32d5b7951f4
```

**Response — 200 OK (once completed)**
```json
{
  "submission_id": "sub_835f6aca-317e-4171-be78-f32d5b7951f4",
  "title": "The Last Roast",
  "status": "completed",
  "processing_tier": "rich",
  "provider_used": "claude/claude-sonnet-4-6",
  "analysis": {
    "content_classification": "Feature film logline — animated comedy-thriller",
    "themes": ["corporate conspiracy", "food culture", "unlikely hero"],
    "strengths": ["strong franchise hook", "clear ticking-clock structure"],
    "opportunities": ["Expand Mocha's ensemble cast", "Lean into the absurdist premise"],
    "risks_or_ambiguities": ["Tone balance between comedy and thriller is untested"],
    "recommended_next_actions": ["Request the first 10 pages", "Confirm franchise IP status"],
    "greenlight_recommendation": "needs_review"
  }
}
```

### 4. Link the character to the submission

```bash
curl -X POST http://localhost:8000/characters/matches \
  -H "Content-Type: application/json" \
  -d '{
    "submission_id": "sub_835f6aca-317e-4171-be78-f32d5b7951f4",
    "character_id": "char_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "confidence_score": 95,
    "match_reason": "Protagonist is explicitly named Mocha and references the Brew & Crew franchise"
  }'
```

**Response — 200 OK**
```json
{
  "submission_id": "sub_835f6aca-317e-4171-be78-f32d5b7951f4",
  "character_id": "char_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "confidence_score": 95,
  "match_reason": "Protagonist is explicitly named Mocha and references the Brew & Crew franchise"
}
```

### 5. Query character → submissions

```bash
curl http://localhost:8000/characters/char_a1b2c3d4-e5f6-7890-abcd-ef1234567890/submissions
```

**Response — 200 OK**
```json
{
  "character_id": "char_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "name": "Mocha",
  "franchise": "Brew & Crew",
  "matches": [
    {
      "submission_id": "sub_835f6aca-317e-4171-be78-f32d5b7951f4",
      "title": "The Last Roast",
      "content_type": "feature film logline",
      "target_audience": "Adults 18–35 who enjoy animated comedies",
      "status": "completed",
      "confidence_score": 95,
      "match_reason": "Protagonist is explicitly named Mocha and references the Brew & Crew franchise"
    }
  ]
}
```

### 6. Query submission → characters

```bash
curl http://localhost:8000/submissions/sub_835f6aca-317e-4171-be78-f32d5b7951f4/characters
```

**Response — 200 OK**
```json
{
  "submission_id": "sub_835f6aca-317e-4171-be78-f32d5b7951f4",
  "title": "The Last Roast",
  "content_type": "feature film logline",
  "characters": [
    {
      "character_id": "char_a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "name": "Mocha",
      "franchise": "Brew & Crew",
      "confidence_score": 95,
      "match_reason": "Protagonist is explicitly named Mocha and references the Brew & Crew franchise"
    }
  ]
}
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
| Character Registry | Complete |
| Character Matching | Complete |
| Bidirectional Lookup | Complete |
| Authentication | Future Work |
| Distributed Jobs | Future Work |
| PostgreSQL | Future Work |
| Automatic Character Matching | Future Work |
| Embedding-Based Similarity | Future Work |
| Observability | Partial |

---

## Future Enhancements

These represent natural next steps given the current architecture.

| Enhancement | Value | Complexity |
|---|---|---|
| **Automatic character matching** | Run character detection as part of AI analysis, populating `SubmissionCharacter` without a manual API call | Medium |
| **Embedding-based similarity matching** | Match submissions to characters using vector similarity rather than exact lookup; enables discovery of untagged content featuring known characters | High |
| **Character search endpoint** | `GET /characters/?name=Mocha&franchise=Brew+%26+Crew` with fuzzy matching for registry lookup at scale | Low |
| **Human review workflow for low-confidence matches** | Flag matches below a confidence threshold for manual review before they surface in production queries | Medium |
| **Vector search integration** | Replace manual matching with a vector store (e.g., pgvector) for approximate nearest-neighbor character lookup against submission content | High |
| **Character relationship graph** | Model relationships between characters (e.g., same franchise, same universe, antagonist/protagonist pairs) to support franchise-level queries | High |
| **Semantic submission deduplication** | Catch re-worded versions of the same concept using embedding similarity rather than SHA-256 exact matching | Medium |
| **Human review workflows** | Allow reviewers to annotate, override, or escalate AI recommendations | High |
| **Background job queue** | Replace `BackgroundTasks` with Celery + Redis for retry logic and task observability | Medium |
| **Authentication and authorization** | API key or JWT auth; per-user submission and character ownership | Medium |
| **PostgreSQL migration** | Required for write concurrency and production reliability | Low |
| **Analytics dashboard** | Recommendation distribution, tier usage, processing latency, character match frequency | High |

---

## Tradeoffs and Production Considerations

### SQLite

SQLite was chosen for simplicity and zero-dependency local setup. It is appropriate for this project's scope. In production, SQLite's single-writer model becomes a bottleneck under concurrent write load. The `DATABASE_URL` environment variable is the only change required to migrate to PostgreSQL — SQLAlchemy abstracts the difference at the query level. Alembic would be added for schema versioning.

### FastAPI BackgroundTasks vs. Celery

`BackgroundTasks` runs the analysis function in the same process after the HTTP response is sent. This is sufficient for low-to-moderate submission volumes and requires no external infrastructure. The tradeoff: there is no retry mechanism, no visibility into queued work, and no guarantee of task completion if the process restarts mid-execution.

Celery + Redis addresses all three at the cost of operational complexity. The migration is low-risk because `run_analysis` is already a standalone function with no coupling to the request context.

### Polling vs. Webhooks

Clients poll `GET /submissions/{id}` to check for completion. Polling is simple to implement and reason about. The practical downside is unnecessary requests during the processing window. Webhooks or Server-Sent Events are the natural next step once a client application exists to receive them.

### Manual vs. Automatic Character Matching

The current character matching workflow is explicit: a client creates a match via `POST /characters/matches`. This is intentional — it separates the concern of character identity resolution from AI analysis, keeps the two systems independently testable, and allows human reviewers to set match confidence scores. The tradeoff is that matching is not automatic. Automatic matching during analysis, with AI-assigned confidence scores and human review for low-confidence results, is the natural evolution documented in Future Enhancements.

### Provider Architecture

Adding a new model or provider requires implementing `AnalysisProvider.analyze()` and setting a `PROVIDER_MODE` value. No changes to the API contract, database schema, or test suite are required.

---

## Lessons Learned

**1. Build the architecture before the AI integration.**
The mock provider was built first, deliberately. This made it possible to validate the full API design, database schema, duplicate detection, and submission workflow without any external dependency. When Claude was introduced, it became a configuration change rather than a system redesign.

**2. AI-generated code still requires engineering judgment.**
AI accelerated implementation, but architecture, tradeoff analysis, debugging, and final design decisions required deliberate evaluation: the duplicate detection strategy, the provider abstraction design, the tier routing threshold, and which improvements were worth implementing versus documenting as future work.

**3. Real AI integration changes system design.**
The mock provider responded instantly. Claude analysis took 10–20 seconds. That gap exposed a real architectural constraint: long-running AI calls should not block API requests. The system evolved from synchronous to asynchronous processing as a direct consequence of integrating a live model.

**4. Status lifecycles become meaningful once work is asynchronous.**
The `status` field existed as a placeholder early on. After introducing background processing, `processing`, `completed`, and `failed` became load-bearing parts of the API contract and a natural foundation for a future job queue — without changing the external interface.

**5. Testing uncovers architecture issues, not just bugs.**
Building the test suite surfaced a non-obvious issue: SQLite in-memory databases are scoped to a single connection. Querying from a different connection yields "no such table." The fix — `StaticPool` — required understanding SQLAlchemy connection pool behavior.

**6. Entity separation pays off as the system grows.**
Keeping Character and Submission as separate entities with a junction table made it straightforward to add bidirectional lookup, confidence scores, and match metadata without touching the submission schema or analysis pipeline. The boundary was correct from the start.

**7. Duplicate protection belongs at the application layer.**
Database unique constraints prevent duplicates but cannot return a useful response — only a generic integrity error. Checking at the application layer allows returning the existing entity's ID in the conflict response, which is what clients actually need.

**8. Production readiness is often about operational concerns.**
The most durable improvements were not new endpoints. Pagination, health checks, Docker support, environment configuration, structured logging, error handling in the background task, and an automated test suite contributed more to production readiness than additional features would have.

**9. Simple solutions are often the right solutions.**
`BackgroundTasks` solved the async problem without introducing Celery, Redis, or a worker process. The right criterion was whether the solution addressed the actual problem at the current scale. Complexity should be earned.

**10. Understanding the business problem matters as much as the code.**
Greenlight is not a CRUD API. It is a creative review workflow. Duplicate detection, processing tiers, structured recommendations, character identity mapping, and bidirectional lookup were each designed around how creative teams discover and evaluate submissions — not around what was easiest to implement.

---

## How AI Was Used During Development

AI-assisted development tools were used throughout this project as engineering collaborators.

- **Architecture review** — the provider abstraction, schema design, async processing approach, and character registry data model were reviewed and refined through conversation before being implemented.
- **Code generation with evaluation** — generated implementations were reviewed, questioned, and sometimes rejected. The `StaticPool` fix, the `patch.dict("os.environ")` pattern in unit tests, and the `SessionLocal` injection in the background task fixture were outcomes of debugging sessions, not first-draft outputs.
- **Tradeoff analysis** — used to pressure-test decisions such as synchronous vs. asynchronous processing, mock-first development, manual vs. automatic character matching, and pagination strategy.
- **Test design** — test structure, coverage gaps, and edge cases were identified through discussion and implemented deliberately.

The engineering decisions — what to build, how it is structured, and what was deferred — reflect deliberate judgment. AI accelerated execution; it did not replace design thinking.

---

## Closing Thoughts

Greenlight was designed as a practical exploration of how AI can assist, rather than replace, creative decision-making.

The system evolved significantly during development. The initial focus on AI-assisted submission intake and analysis expanded into a character identity and matching layer — a natural extension when treating creative content as structured, queryable data rather than just text. The architecture was kept modular throughout: the character registry, matching layer, and AI analysis pipeline are independently deployable concerns that happen to share a database.

The result is a fully tested, containerized, AI-assisted backend with a live cloud deployment, a character registry with bidirectional search, and a clear path toward automatic matching, vector similarity, and human review workflows.
