# Greenlight

**An AI-powered backend platform for creative content analysis, persistent character identity management, and intelligent media discovery.**

**Author:** Deepali Sethia  
**Stack:** Python · FastAPI · SQLAlchemy · SQLite · Pydantic · Anthropic Claude API · Docker · Render · Pytest

| Resource | URL |
|---|---|
| API Base URL | https://greenlight-265o.onrender.com |
| Swagger UI | https://greenlight-265o.onrender.com/docs |
| Health Check | https://greenlight-265o.onrender.com/health |

![Swagger UI](docs/swagger.png)

> *The interesting parts are the decisions about what to separate, what to automate, and where to draw the boundary between AI reasoning and deterministic validation.*

---

## Why Greenlight?

Creative studios receive thousands of pitches, briefs, scripts, and story ideas. AI can summarize a single submission — but that's not the actual bottleneck for a production team.

The harder questions look like this:

- *Have we seen this character before?*
- *Which submissions feature Captain Pickles?*
- *Are these two characters actually the same identity?*
- *Which franchises show up most often in what we're receiving?*

These questions require more than text summarization. They require structured analysis, persistent identity records, and automated relationship mapping across submissions. That's what Greenlight is built to do.

Greenlight serves as an AI-assisted creative intelligence platform, helping studios transform unstructured creative submissions into structured, searchable knowledge.

---

## Engineering Journey

Greenlight began as a take-home project to analyze creative submissions with AI. As I worked on it, I started asking how a production system would evolve beyond analyzing one submission at a time.

That question led to persistent character identities, automated matching, bidirectional discovery, and a modular AI architecture. The project gradually shifted from demonstrating API development to exploring how large language models and deterministic backend systems can work together to organize and reason about creative content at scale.

The evolution had a clear shape:

```
Phase 1: Submit → AI Analysis → Structured Result

Phase 2: Submit → AI Analysis → Character Registry → Manual Linking

Phase 3: Submit → AI Analysis → AI Candidate Discovery → Rule Validation → Auto-Linked Registry
```

Each phase answered a limitation from the one before it.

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

## Architecture

Greenlight is organized into four layers, each owning exactly one concern:

```
┌────────────────────────────────┐
│           Routes               │
│  HTTP — parsing, status codes  │
│  response shaping              │
└───────────────┬────────────────┘
                │
┌───────────────▼────────────────┐
│           Services             │
│  Business logic — tier routing │
│  provider selection, matching  │
└───────────────┬────────────────┘
                │
┌───────────────▼────────────────┐
│           Providers            │
│  AI integration — model calls  │
│  prompt construction,          │
│  structured output validation  │
└───────────────┬────────────────┘
                │
┌───────────────▼────────────────┐
│       Models / Schemas         │
│  Persistence (ORM) and         │
│  validation (Pydantic)         │
└────────────────────────────────┘
```

This separation means the AI integration can be swapped without touching routes, and the database schema can change without touching providers. Each layer is independently testable.

The diagram above describes **code organization**. The diagram below describes **request execution** — how data flows at runtime:

```
Client
  │
  ▼
FastAPI (Routes)
  │
  ▼
Business Services
  │
  ├──→ Claude (AI analysis + candidate discovery)
  │
  ▼
Database
  │
  ▼
Character Registry
  │
  ▼
REST API Response
```

### Submission Lifecycle

```
POST /submissions/
       │
       ▼
  Pydantic validation
       │
       ▼
  SHA-256 duplicate check ──── duplicate ──→  409 Conflict
       │
       ▼
  Write to DB (status=processing)
       │
       ├──→  202 Accepted  { submission_id, status: "processing" }
       │
       ▼  [BackgroundTask]
  analyze_submission()
       │
       ├── success → update DB (status=completed)
       │              │
       │              ▼
       │         ClaudeGuidedCharacterMatcher
       │              │
       │              ├── Claude Haiku: extract candidate names
       │              └── RuleBasedMatcher: validate + write SubmissionCharacter rows
       │
       └── failure → update DB (status=failed)
```

### Project Structure

```
app/
├── main.py                          # App factory, router registration
├── models.py                        # Submission, Character, SubmissionCharacter ORM models
├── schemas.py                       # Pydantic request/response contracts
├── database.py                      # Engine, session factory, get_db dependency
├── routes/
│   ├── submissions.py               # Submission intake + character lookup
│   └── characters.py                # Character registry + matching
└── services/
    ├── analysis_service.py          # Tier routing, provider selection
    ├── providers.py                 # AnalysisProvider ABC + Claude and Mock implementations
    ├── character_discovery_service.py  # Claude Haiku candidate extraction
    └── character_matching_service.py   # CharacterMatcher ABC + Rule-based + Claude-guided
```

---

## Key Engineering Decisions

### Provider Abstraction

Analysis is routed through an `AnalysisProvider` abstract base class:

```python
class AnalysisProvider(ABC):
    name: str

    @abstractmethod
    def analyze(self, submission: dict) -> dict: ...
```

Both `ClaudeAnalysisProvider` and `MockAnalysisProvider` implement this interface. The active provider is selected at runtime via the `PROVIDER_MODE` environment variable. Adding a new model or vendor requires implementing one class and setting one config value — no changes to the API layer, database schema, or test suite.

The mock provider was built first, deliberately. This let the full API, database schema, and business logic be validated without any external dependency. When Claude was integrated, it became a configuration change rather than a redesign.

### Asynchronous Background Processing

LLM inference takes 10–20 seconds for rich-tier submissions. Blocking the request thread for that duration limits concurrency and creates a poor client experience. Submissions are accepted immediately with `status=processing` and a `202 Accepted` response. Analysis runs as a FastAPI `BackgroundTask` and updates the record on completion or failure.

The `status` field started as a placeholder. After introducing async processing, `processing`, `completed`, and `failed` became load-bearing parts of the API contract — and a natural foundation for a job queue migration without changing the external interface.

### Structured Output via Pydantic

Claude analysis is requested using `client.messages.parse(output_format=AnalysisResult)`, which constrains the model's response to a validated Pydantic schema. This eliminates manual JSON parsing and ensures type mismatches or refusals are caught at the boundary rather than silently stored.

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

### Processing Tiers

Content length determines which Claude model handles the request:

| Tier | Condition | Model |
|---|---|---|
| `fast` | content < 500 chars | `claude-haiku-4-5-20251001` — low latency, cost-efficient |
| `rich` | content ≥ 500 chars | `claude-sonnet-4-6` — higher reasoning quality, longer context |

The 500-character threshold routes loglines through Haiku and full excerpts through Sonnet. It's a single constant and can be tuned without structural changes.

### Submission Deduplication

Incoming submissions are fingerprinted with a SHA-256 hash of normalized title and content:

```python
def build_content_hash(title: str, content: str) -> str:
    normalized = f"{title.strip().lower()}:{content.strip().lower()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
```

Normalization makes detection case- and whitespace-insensitive. The hash is stored in a unique-indexed column, so duplicates are rejected before any analysis is attempted. This is exact-match deduplication; semantic deduplication via embeddings is a documented future enhancement.

### Separation of Character and Submission Entities

A submission is ephemeral: a piece of creative content tied to a specific analysis run. A character is persistent: an identity that exists independently and may appear across many submissions.

Keeping them as separate entities with a junction table means character records can be managed, searched, and updated without coupling them to the submission lifecycle. It also means `SubmissionCharacter` can carry match-specific data — `confidence_score` and `match_reason` — that belongs to the association itself, not to either entity.

---

## AI-Guided Character Identity Resolution

This is the most architecturally interesting part of the system, and it evolved through three distinct stages.

### Stage 1: Manual linking

The first version required an explicit API call to link a character to a submission. Accurate, but not scalable — a producer has to know which characters to look for.

### Stage 2: Naive automatic matching

The next version ran a rule-based scorer against every character in the registry on each submission. It worked for small registries, but had two problems:

- **It didn't scale.** O(submissions × characters) comparisons grow linearly with the registry.
- **It produced false positives.** Unrelated characters with overlapping traits (brown fur, coffee, etc.) matched submissions they shouldn't.

### Stage 3: AI-guided candidate generation + deterministic validation

The production architecture separates discovery from validation:

```
Submission Text
       │
       ▼
  Claude Haiku (ClaudeCharacterDiscoveryService)
  "Which characters from the registry might appear here?"
       │
       ▼
  Candidate Names + Initial Confidence Scores
       │
       ▼
  RuleBasedCharacterMatcher
  Score candidates against name, aliases, visual traits, franchise
       │
       ▼
  Write SubmissionCharacter rows for validated matches
       │
       ▼
  Character Registry (bidirectional lookup ready)
```

**Why this is better than the naive approach:**

Claude reads the submission text and identifies the most likely character candidates before any comparison happens. The rule-based scorer then validates only those candidates against the registry — not every character in it. This eliminates unnecessary comparisons, reduces false positives from trait overlap, and creates a matching pipeline that stays fast as the registry grows.

By reducing comparisons from the entire registry to a small candidate set, the matching pipeline scales with registry size while maintaining deterministic validation.

The `CharacterMatcher` abstract base class keeps both matcher implementations independently testable and swappable. The explicit `POST /characters/matches` endpoint is still available for human reviewers who want to create or override a match manually.

### Bidirectional Lookup

Both traversal directions are first-class endpoints, returning enriched results with match metadata:

- `GET /characters/{character_id}/submissions` — all submissions featuring a known character
- `GET /submissions/{submission_id}/characters` — all characters identified in a given submission

---

## API Reference

Full interactive API documentation — including request/response schemas, example payloads, and live execution — is available through the integrated Swagger UI at `/docs`.

The surface area at a glance:

| Group | Endpoints |
|---|---|
| Submissions | `POST /submissions/` · `GET /submissions/` · `GET /submissions/{id}` · `GET /submissions/{id}/characters` · `DELETE /submissions/{id}` |
| Characters | `POST /characters/` · `GET /characters/` · `POST /characters/matches` · `GET /characters/{id}/submissions` |
| Health | `GET /health` |

---

## Example Workflow

### 1. Register a character

```bash
curl -X POST http://localhost:8000/characters/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Mocha",
    "franchise": "Brew & Crew",
    "description": "A fast-talking espresso-fueled investigator with a nose for trouble.",
    "aliases": ["The Barista", "Mocha Joe"],
    "visual_traits": ["brown fur", "apron", "oversized coffee cup"]
  }'
```

### 2. Submit a logline

```bash
curl -X POST http://localhost:8000/submissions/ \
  -H "Content-Type: application/json" \
  -d '{
    "title": "The Last Roast",
    "content": "When Mocha, a caffeine-fueled detective from the Brew & Crew universe, uncovers a conspiracy threatening the world'\''s coffee supply, she has 24 hours to expose the truth — or watch civilization crumble one empty cup at a time.",
    "content_type": "feature film logline",
    "metadata": { "tags": ["animation", "comedy", "Brew & Crew"] }
  }'
```

Returns immediately: `{ "submission_id": "sub_...", "status": "processing" }`

### 3. Poll for completion

```bash
curl http://localhost:8000/submissions/sub_835f6aca-...
```

When `status=completed`, the response includes structured AI analysis and any character matches that were automatically discovered.

### 4. Query character → submissions

```bash
curl http://localhost:8000/characters/char_a1b2c3d4-.../submissions
```

Returns all submissions where Mocha was identified, with confidence scores and match reasons.

---

## Testing

The test suite contains **38 tests** across two files, running in under 2 seconds with no external dependencies.

**Integration tests** (`tests/test_api.py`) use FastAPI's `TestClient` with a fresh in-memory SQLite database per test and a mocked `analyze_submission` function. Claude is never called during the test run.

**Unit tests** (`tests/test_units.py`) pin behavior for `build_content_hash` (determinism, case insensitivity, whitespace normalization) and `analyze_submission` (tier routing at boundary, provider selection, return shape).

```bash
pytest tests/ -v
pytest tests/ --cov=app --cov-report=term-missing
```

Coverage: 68% overall, 100% on core business logic (`main.py`, `schemas.py`, `analysis_service.py`). The `characters.py` gap (23%) reflects routes added after the integration suite was written; closing that is the near-term priority.

---

## Roadmap

```
Current
───────────────────────────────────────
Submission
  │
  ▼
Claude Analysis
  │
  ▼
Candidate Discovery
  │
  ▼
Rule Validation
  │
  ▼
Character Registry

Next
───────────────────────────────────────
  │
  ▼
Embedding-based Semantic Search
  │
  ▼
Vector Similarity
  │
  ▼
Knowledge Graph
  │
  ▼
Cross-franchise Discovery
  │
  ▼
Studio Recommendation Engine
```

---

## Tradeoffs and What Comes Next

### SQLite → PostgreSQL

SQLite was chosen for zero-dependency local setup. The `DATABASE_URL` environment variable is the only change required to migrate — SQLAlchemy abstracts the difference. Alembic would be added for schema versioning.

### BackgroundTasks → Celery

`BackgroundTasks` runs analysis in the same process after the HTTP response is sent. No retry mechanism, no queue visibility, no guarantee of completion if the process restarts. The migration is low-risk because `run_analysis` is already a standalone function with no coupling to the request context.

### Polling → Webhooks

Clients poll `GET /submissions/{id}` for completion. Simple to implement and reason about. The natural next step is Server-Sent Events or webhooks once a client application exists to receive them.

### Exact-Match Deduplication → Semantic Similarity

SHA-256 catches exact duplicates. Two submissions describing the same concept with different wording will not be detected. Embedding-based similarity matching is the right next step here.

### Future Enhancements

| Enhancement | Value |
|---|---|
| Embedding-based character matching | Match via vector similarity; discovers untagged content |
| Character search endpoint | `GET /characters/?name=Mocha` with fuzzy matching |
| Low-confidence match review queue | Flag uncertain matches for human review before surfacing |
| Character relationship graph | Model franchise, universe, and antagonist/protagonist relationships |
| Authentication | API key or JWT; per-user submission and character ownership |
| Analytics | Recommendation distribution, tier usage, match frequency |

---

## Lessons Learned

- **Provider abstraction paid off immediately.** Building the mock provider first meant the entire API, database schema, and business logic were stable before a single Claude call was made. Adding Claude became a one-class, one-config-value change — not a redesign.

- **Async processing changed the API contract in a meaningful way.** The `status` field started as a placeholder. Once analysis ran in the background, `processing`, `completed`, and `failed` became load-bearing parts of the interface — and a natural seam for a future job queue migration without touching the external contract.

- **Separating `Character` and `Submission` unlocked the whole identity layer.** Treating them as distinct entities with a junction table meant characters could be managed, searched, and updated independently of any submission lifecycle. The `confidence_score` and `match_reason` fields on `SubmissionCharacter` could only exist cleanly because of that separation.

- **Hybrid AI + deterministic validation outperformed either approach alone.** Purely rule-based matching scaled poorly and produced false positives. Purely AI-based matching is opaque and harder to audit. The combination — Claude for candidate generation, rules for validation — is more accurate, more transparent, and faster than either in isolation.

---

## Local Setup

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

| Variable | Default | Description |
|---|---|---|
| `PROVIDER_MODE` | `mock` | `mock` or `claude` |
| `ANTHROPIC_API_KEY` | — | Required when `PROVIDER_MODE=claude` |
| `DATABASE_URL` | `sqlite:///./submissions.db` | SQLAlchemy connection string |

### Docker

```bash
docker build -t greenlight .
docker run -p 8000:8000 -e PROVIDER_MODE=mock greenlight

# With Claude:
docker run -p 8000:8000 -e PROVIDER_MODE=claude -e ANTHROPIC_API_KEY=your_key greenlight
```

---

## Closing Thoughts

Greenlight is not a CRUD API. It started as AI-powered submission analysis, grew into a persistent character registry, and evolved into a hybrid identity resolution pipeline — each phase motivated by a concrete limitation in the one before it.

The character discovery pipeline captures that evolution well: Claude identifies candidates because it understands natural language; the rule-based scorer validates them because rules are auditable, predictable, and fast. Neither alone is the right tool. Together, they make the system more accurate and more scalable than either approach in isolation.
