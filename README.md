# Greenlight

**An AI-powered creative intelligence platform for script coverage, character identity resolution, and story evaluation — designed for studio development workflows.**

**Author:** Deepali Sethia

**Backend:** Python · FastAPI · SQLAlchemy · SQLite · Pydantic · Anthropic Claude API · Pytest · Docker · Render  
**Frontend:** React · TypeScript · Vite · React Router · Axios

| Resource | URL |
|---|---|
| API Base | https://greenlight-265o.onrender.com |
| Swagger UI | https://greenlight-265o.onrender.com/docs |
| Health Check | https://greenlight-265o.onrender.com/health |

![Greenlight Studio UI](docs/greenlight-studio.png)

> *The interesting parts are the decisions about what to separate, what to automate, and where to draw the boundary between AI reasoning and deterministic validation.*

---

## Demo Highlights

- Submit creative material for AI-generated script coverage
- View structured story evaluation: themes, strengths, concerns, recommendations
- Discover related submissions ranked by embedding similarity
- Track persistent character identities across the full submission library
- Explore everything through the Greenlight Studio React dashboard

---

## Why Greenlight?

Creative studios receive thousands of pitches, briefs, scripts, and story ideas. AI can summarize a single submission — but that's not the actual bottleneck for a production team.

The harder questions look like this:

- *Have we seen this character before?*
- *Which submissions feature Captain Pickles?*
- *Are these two characters actually the same identity?*
- *Which recent submissions are most similar to this one?*

These questions require more than text summarization. They require structured analysis, persistent identity records, automated relationship mapping, and content similarity search — across every submission in the system. That's what Greenlight is built to do.

---

## Engineering Journey

Greenlight began as a take-home project to analyze creative submissions with AI. As I built it, I kept asking how a production system would evolve beyond analyzing one submission at a time.

That question led to persistent character identities, automated matching, bidirectional discovery, embedding-based similarity, and a modular AI architecture. The project gradually shifted from demonstrating API development to exploring how large language models and deterministic backend systems can work together to organize and reason about creative content at scale.

The evolution had a clear shape:

```
Phase 1: Submit → AI Analysis → Structured Result

Phase 2: Submit → AI Analysis → Character Registry → Manual Linking

Phase 3: Submit → AI Analysis → AI Candidate Discovery → Rule Validation → Auto-Linked Registry
         + Embeddings → Cosine Similarity → Related Submission Discovery
         + React Frontend → Greenlight Studio (coverage UI for development executives)
```

Each phase answered a concrete limitation in the one before it.

---

## Quick Start

### Backend

```bash
git clone <repo-url>
cd bigshot-takehome

python -m venv venv
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

uvicorn app.main:app --reload
```

| Variable | Default | Description |
|---|---|---|
| `PROVIDER_MODE` | `mock` | `mock` runs without API calls. `claude` uses the real model. |
| `ANTHROPIC_API_KEY` | — | Required when `PROVIDER_MODE=claude` |
| `DATABASE_URL` | `sqlite:///./submissions.db` | SQLAlchemy connection string |

### Frontend

```bash
cd frontend
npm install
npm run dev
```

| URL | Description |
|---|---|
| http://localhost:5173 | Greenlight Studio (development UI) |
| http://localhost:8000/docs | Interactive API documentation |
| http://localhost:8000/health | Health check |

### Docker

```bash
docker build -t greenlight .
docker run -p 8000:8000 -e PROVIDER_MODE=mock greenlight

# With Claude:
docker run -p 8000:8000 \
  -e PROVIDER_MODE=claude \
  -e ANTHROPIC_API_KEY=your_key \
  greenlight
```

---

## Architecture

### Layer Model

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
│  embeddings, similarity        │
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

### Request Flow

```
React Frontend (Greenlight Studio)
  │
  ▼
FastAPI (Routes)
  │
  ▼
Business Services
  │
  ├──→ Claude (AI analysis + character candidate discovery)
  ├──→ Embedding Service (vector generation per submission)
  │
  ▼
Database
  │
  ├──→ Character Registry (bidirectional lookup)
  └──→ Similarity Engine (cosine search across embeddings)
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
  Generate embedding (embedding_service)
       │
       ▼
  Write to DB (status=processing, embedding stored)
       │
       ├──→  202 Accepted  { submission_id, status: "processing" }
       │
       ▼  [BackgroundTask]
  analyze_submission()
       │
       ├── success → update DB (status=completed, analysis_json stored)
       │              │
       │              ▼
       │         ClaudeGuidedCharacterMatcher
       │              │
       │              ├── Claude Haiku: extract candidate character names
       │              └── RuleBasedMatcher: validate + write SubmissionCharacter rows
       │
       └── failure → update DB (status=failed)
```

### Project Structure

```
app/
├── main.py                              # App factory, CORS, router registration
├── models.py                            # Submission, Character, SubmissionCharacter (ORM)
├── schemas.py                           # Pydantic request/response contracts
├── database.py                          # Engine, session factory, get_db dependency
├── routes/
│   ├── submissions.py                   # Intake, similarity, character lookup
│   └── characters.py                    # Registry CRUD + matching
└── services/
    ├── analysis_service.py              # Tier routing, provider selection
    ├── providers.py                     # AnalysisProvider ABC + Claude/Mock implementations
    ├── embedding_service.py             # Deterministic mock embedding generation
    ├── similarity_service.py            # cosine_similarity + find_similar_submissions
    ├── character_discovery_service.py   # Claude Haiku: extract candidate names from text
    └── character_matching_service.py    # CharacterMatcher ABC + Rule-based + Claude-guided

frontend/
├── src/
│   ├── api/client.ts                    # Axios API client
│   ├── types/index.ts                   # TypeScript types matching API schemas
│   ├── components/                      # Layout, Sidebar, Header, cards, forms, panels
│   └── pages/                           # Dashboard (slate view) + SubmissionDetail (coverage report)
└── vite.config.ts                       # Dev server with /api proxy to :8000

tests/
├── test_api.py                          # 29 integration tests (TestClient + in-memory SQLite)
└── test_units.py                        # 23 unit tests (hash, analysis, cosine similarity)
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

Both `ClaudeAnalysisProvider` and `MockAnalysisProvider` implement this interface. The active provider is selected at runtime via `PROVIDER_MODE`. Adding a new model or vendor requires implementing one class and setting one config value — no changes to routes, schema, or tests.

The mock provider was built first, deliberately. The full API, database schema, and business logic were stable before a single Claude call was made.

### Asynchronous Background Processing

LLM inference takes 10–20 seconds for rich-tier submissions. Blocking the request thread for that duration limits concurrency and creates a poor client experience. Submissions are accepted immediately with `status=processing` and a `202 Accepted` response. Analysis runs as a FastAPI `BackgroundTask` and writes the result on completion or failure.

The `status` field started as a placeholder. After introducing async processing, `processing`, `completed`, and `failed` became load-bearing parts of the API contract — and a natural seam for a future job queue migration without changing the external interface.

### Structured Output via Pydantic

Claude analysis is requested using `client.messages.parse(output_format=AnalysisResult)`, which constrains the model's response to a validated Pydantic schema. Type mismatches or refusals are caught at the boundary rather than silently stored.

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

The 500-character threshold routes loglines through Haiku and full excerpts through Sonnet. It is a single constant and can be tuned without structural changes.

### Submission Deduplication

Incoming submissions are fingerprinted with a SHA-256 hash of normalized title and content:

```python
def build_content_hash(title: str, content: str) -> str:
    normalized = f"{title.strip().lower()}:{content.strip().lower()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
```

Normalization makes detection case- and whitespace-insensitive. The hash is stored in a unique-indexed column, so duplicates are rejected before any analysis is attempted.

### Embedding-Based Similarity Search

Every submission receives a 128-dimensional embedding at intake, generated deterministically from the content:

```python
def generate_embedding(text: str) -> dict:
    seed = int(hashlib.sha256(text.encode()).hexdigest(), 16)
    embedding = []
    for _ in range(DIMENSIONS):
        seed = (seed * LCG_A + LCG_C) & 0xFFFFFFFFFFFFFFFF
        embedding.append(round(((seed >> 33) / 0x7FFFFFFF) - 1.0, 6))
    return {"embedding": embedding, "model": "mock-v1"}
```

The current implementation uses a deterministic LCG seeded from SHA-256 — identical to the deduplication hash in concept, but producing a vector rather than a scalar. This makes the full similarity pipeline testable without a live embedding model. Swapping in real embeddings (OpenAI `text-embedding-3-small`, or a future Claude embeddings API) is a single function change.

Similarity is computed with cosine distance at query time, in-memory over the stored embeddings:

```python
GET /submissions/{id}/similar?limit=5
```

The response returns submission IDs, titles, content types, and a `similarity_score` in `[−1, 1]`. The frontend renders these as a "Related Projects" panel alongside the coverage report.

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

Claude reads the submission and identifies likely character candidates before any comparison happens. The rule-based scorer then validates only those candidates — not every character in the registry. This eliminates unnecessary comparisons, reduces false positives from trait overlap, and keeps the matching pipeline fast as the registry grows.

The `CharacterMatcher` abstract base class keeps both implementations independently testable and swappable. The explicit `POST /characters/matches` endpoint remains available for human reviewers who need to create or override a match.

### Bidirectional Lookup

Both traversal directions are first-class endpoints, returning enriched results with match metadata:

- `GET /characters/{character_id}/submissions` — all submissions featuring a known character
- `GET /submissions/{submission_id}/characters` — all characters identified in a given submission

---

## API Reference

Full interactive documentation — including request/response schemas, example payloads, and live execution — is available at `/docs`.

| Group | Endpoints |
|---|---|
| Submissions | `POST /submissions/` · `GET /submissions/` · `GET /submissions/{id}` · `DELETE /submissions/{id}` |
| Discovery | `GET /submissions/{id}/characters` · `GET /submissions/{id}/similar` |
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

When `status=completed`, the response includes structured AI analysis and any character matches discovered automatically.

### 4. Find similar submissions

```bash
curl http://localhost:8000/submissions/sub_835f6aca-.../similar?limit=5
```

Returns the top 5 submissions ranked by cosine similarity to this one.

### 5. Query character → submissions

```bash
curl http://localhost:8000/characters/char_a1b2c3d4-.../submissions
```

Returns all submissions where Mocha was identified, with confidence scores and match reasons.

---

## Testing

The test suite contains **52 tests** across two files.

**Integration tests** (`tests/test_api.py`, 29 tests) use FastAPI's `TestClient` with a fresh in-memory SQLite database per test function and a patched `analyze_submission`. Claude is never called during the test run.

**Unit tests** (`tests/test_units.py`, 23 tests) cover:
- `build_content_hash` — determinism, case insensitivity, whitespace normalization, manual SHA-256 verification
- `analyze_submission` — tier routing at the 500-character boundary, provider selection per `PROVIDER_MODE`, return shape
- `cosine_similarity` — identical vectors, orthogonal vectors, opposite vectors, zero vectors, mismatched lengths, symmetry, known geometric values

```bash
pytest tests/ -v
pytest tests/ --cov=app --cov-report=term-missing
```

---

## Tradeoffs and What Comes Next

### SQLite → PostgreSQL

SQLite was chosen for zero-dependency local setup. The `DATABASE_URL` environment variable is the only change required to migrate — SQLAlchemy abstracts the difference. Alembic would be added for schema versioning.

### BackgroundTasks → Celery

`BackgroundTasks` runs analysis in the same process after the HTTP response is sent. No retry mechanism, no queue visibility, no completion guarantee if the process restarts. The migration is low-risk because `run_analysis` is already a standalone function with no coupling to the request context.

### Polling → Webhooks / SSE

Clients poll `GET /submissions/{id}` for completion. The natural next step is Server-Sent Events or webhooks — the frontend already polls on a 2.5-second interval and would benefit from a push model.

### Mock Embeddings → Real Embeddings

The current embedding service generates deterministic vectors via an LCG seeded from SHA-256. This makes the full pipeline — storage, cosine similarity, related-submission retrieval — testable without a live model. Swapping in real embeddings (OpenAI `text-embedding-3-small` or a future Claude embeddings API) is a one-function change with no downstream impact.

### Exact-Match Deduplication → Semantic Deduplication

SHA-256 catches exact duplicates. Two submissions describing the same concept with different wording will not be detected. Once real embeddings are in place, the similarity engine can also serve as a semantic dedup layer.

### Future Enhancements

| Enhancement | Value |
|---|---|
| Real embedding model | Semantic similarity that reflects meaning, not just word overlap |
| Character embedding index | Match characters by vector proximity, not just name/alias rules |
| Low-confidence match review queue | Flag uncertain matches for human review before surfacing |
| Character relationship graph | Model franchise, universe, and antagonist/protagonist relationships |
| Authentication | API key or JWT; per-user submission and character ownership |
| Coverage analytics dashboard | Verdict distribution, tier usage, match frequency over time |

---

## Lessons Learned

**Provider abstraction paid off immediately.** Building the mock provider first meant the entire API, database schema, and business logic were stable before a single Claude call was made. Adding Claude became a one-class, one-config-value change — not a redesign.

**Async processing changed the API contract in a meaningful way.** The `status` field started as a placeholder. Once analysis ran in the background, `processing`, `completed`, and `failed` became load-bearing parts of the interface — and a natural seam for a future job queue migration without touching the external contract.

**Separating `Character` and `Submission` unlocked the whole identity layer.** Treating them as distinct entities with a junction table meant characters could be managed, searched, and updated independently of any submission lifecycle. The `confidence_score` and `match_reason` fields on `SubmissionCharacter` could only exist cleanly because of that separation.

**Hybrid AI + deterministic validation outperformed either approach alone.** Purely rule-based matching scaled poorly and produced false positives. Purely AI-based matching is opaque and harder to audit. The combination — Claude for candidate generation, rules for validation — is more accurate, more transparent, and faster than either in isolation.

**Building the full pipeline before swapping components kept the system testable throughout.** The mock embedding service is not a stub — it is a real implementation of the embedding contract. Every downstream component (similarity search, the `/similar` endpoint, the frontend panel) was built and tested against it. Swapping in a real model is now a safe, bounded change.
