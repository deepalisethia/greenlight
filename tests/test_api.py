"""
End-to-end API tests.

Uses an in-memory SQLite DB and a patched analyze_submission so no real
Claude calls are made. Each test function gets a fresh database via the
db_session fixture.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from unittest.mock import patch

from app.database import Base, get_db
from app.main import app
from app.models import Submission as SubmissionModel

# ── helpers ──────────────────────────────────────────────────────────────────

def _make_test_engine_and_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    return TestingSession


# ── fixtures ─────────────────────────────────────────────────────────────────

MOCK_ANALYSIS = {
    "content_classification": "Feature film logline",
    "themes": ["friendship", "adventure"],
    "target_audience_interpretation": "General audience",
    "strengths": ["Clear concept"],
    "opportunities": ["Expand world-building"],
    "risks_or_ambiguities": ["Tone not yet defined"],
    "recommended_next_actions": ["Commission a treatment"],
    "greenlight_recommendation": "needs_review",
}


@pytest.fixture()
def client():
    TestingSession = _make_test_engine_and_session()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with patch("app.routes.submissions.SessionLocal", TestingSession), \
         patch("app.routes.submissions.analyze_submission",
               return_value=(MOCK_ANALYSIS, "fast", "mock_provider")):
        yield TestClient(app)

    app.dependency_overrides.clear()


@pytest.fixture()
def client_and_db():
    """Yields (TestClient, TestingSession) for tests that need direct DB access."""
    TestingSession = _make_test_engine_and_session()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with patch("app.routes.submissions.SessionLocal", TestingSession), \
         patch("app.routes.submissions.analyze_submission",
               return_value=(MOCK_ANALYSIS, "fast", "mock_provider")):
        yield TestClient(app), TestingSession

    app.dependency_overrides.clear()


# ── health ────────────────────────────────────────────────────────────────────

def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "healthy"
    assert body["database"] == "ok"
    assert "provider_mode" in body


# ── POST /submissions/ ────────────────────────────────────────────────────────

VALID_PAYLOAD = {
    "title": "Neon Frontier",
    "content": "A weary detective in a rain-soaked megacity discovers that the AI managing the city's power grid has developed emotions — and is secretly sabotaging blackouts to protect the residents it has grown to love.",
    "target_audience": "Adults 18–40",
    "content_type": "feature film logline",
    "metadata": {
        "tags": ["sci-fi", "noir"],
        "campaign_goal": "Festival circuit",
    },
}


def test_create_submission_success(client):
    r = client.post("/submissions/", json=VALID_PAYLOAD)
    assert r.status_code == 202
    body = r.json()
    assert "submission_id" in body
    assert body["status"] == "processing"

    # background task runs synchronously in TestClient — poll to verify completion
    r2 = client.get(f"/submissions/{body['submission_id']}")
    assert r2.status_code == 200
    completed = r2.json()
    assert completed["status"] == "completed"
    assert completed["processing_tier"] == "fast"
    assert completed["provider_used"] == "mock_provider"
    assert completed["analysis"]["greenlight_recommendation"] == "needs_review"


def test_create_submission_minimal(client):
    r = client.post("/submissions/", json={
        "title": "Bare Minimum",
        "content": "A story about a person who does the bare minimum every single day.",
    })
    assert r.status_code == 202
    assert "submission_id" in r.json()


def test_create_submission_duplicate_returns_409(client):
    client.post("/submissions/", json=VALID_PAYLOAD)
    r = client.post("/submissions/", json=VALID_PAYLOAD)
    assert r.status_code == 409
    detail = r.json()["detail"]
    assert "submission_id" in detail
    assert detail["status"] == "completed"


def test_create_submission_case_insensitive_dedup(client):
    client.post("/submissions/", json=VALID_PAYLOAD)
    # Same content, different casing — should still be a duplicate
    upper_payload = {**VALID_PAYLOAD, "title": VALID_PAYLOAD["title"].upper()}
    r = client.post("/submissions/", json=upper_payload)
    assert r.status_code == 409


def test_create_submission_missing_title_returns_422(client):
    r = client.post("/submissions/", json={"content": "Some content here that is long enough."})
    assert r.status_code == 422


def test_create_submission_content_too_short_returns_422(client):
    r = client.post("/submissions/", json={"title": "Short", "content": "Too short."})
    assert r.status_code == 422


def test_create_submission_title_too_long_returns_422(client):
    r = client.post("/submissions/", json={
        "title": "X" * 256,
        "content": "Valid content that is definitely long enough to pass validation.",
    })
    assert r.status_code == 422


def test_create_submission_too_many_tags_returns_422(client):
    r = client.post("/submissions/", json={
        **VALID_PAYLOAD,
        "metadata": {"tags": [f"tag{i}" for i in range(25)]},
    })
    assert r.status_code == 422


# ── GET /submissions/ ─────────────────────────────────────────────────────────

def test_list_submissions_empty(client):
    r = client.get("/submissions/")
    assert r.status_code == 200
    assert r.json() == []


def test_list_submissions_returns_created(client):
    client.post("/submissions/", json=VALID_PAYLOAD)
    r = client.get("/submissions/")
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1
    assert items[0]["title"] == VALID_PAYLOAD["title"]


def test_list_submissions_pagination_limit(client):
    payloads = [
        {**VALID_PAYLOAD, "title": f"Film {i}", "content": VALID_PAYLOAD["content"] + f" ({i})"}
        for i in range(5)
    ]
    for p in payloads:
        client.post("/submissions/", json=p)

    r = client.get("/submissions/?limit=3")
    assert r.status_code == 200
    assert len(r.json()) == 3


def test_list_submissions_pagination_offset(client):
    payloads = [
        {**VALID_PAYLOAD, "title": f"Film {i}", "content": VALID_PAYLOAD["content"] + f" ({i})"}
        for i in range(5)
    ]
    for p in payloads:
        client.post("/submissions/", json=p)

    all_items = client.get("/submissions/?limit=100").json()
    page2 = client.get("/submissions/?limit=2&offset=2").json()
    assert page2[0]["submission_id"] == all_items[2]["submission_id"]


def test_list_submissions_limit_above_100_returns_422(client):
    r = client.get("/submissions/?limit=200")
    assert r.status_code == 422


def test_list_submissions_negative_offset_returns_422(client):
    r = client.get("/submissions/?offset=-1")
    assert r.status_code == 422


# ── DELETE /submissions/{id} ──────────────────────────────────────────────────

def test_delete_submission(client):
    created = client.post("/submissions/", json=VALID_PAYLOAD).json()
    sid = created["submission_id"]

    r = client.delete(f"/submissions/{sid}")
    assert r.status_code == 204
    assert r.content == b""


def test_delete_removes_from_list(client):
    created = client.post("/submissions/", json=VALID_PAYLOAD).json()
    sid = created["submission_id"]

    client.delete(f"/submissions/{sid}")

    items = client.get("/submissions/").json()
    assert all(item["submission_id"] != sid for item in items)


def test_delete_allows_resubmit(client):
    client.post("/submissions/", json=VALID_PAYLOAD)
    sid = client.get("/submissions/").json()[0]["submission_id"]
    client.delete(f"/submissions/{sid}")

    r = client.post("/submissions/", json=VALID_PAYLOAD)
    assert r.status_code == 202


def test_delete_not_found_returns_404(client):
    r = client.delete("/submissions/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404


def test_delete_twice_returns_404(client):
    created = client.post("/submissions/", json=VALID_PAYLOAD).json()
    sid = created["submission_id"]

    client.delete(f"/submissions/{sid}")
    r = client.delete(f"/submissions/{sid}")
    assert r.status_code == 404


# ── GET /submissions/{id} ─────────────────────────────────────────────────────

def test_get_submission_by_id(client):
    created = client.post("/submissions/", json=VALID_PAYLOAD).json()
    sid = created["submission_id"]

    r = client.get(f"/submissions/{sid}")
    assert r.status_code == 200
    body = r.json()
    assert body["submission_id"] == sid
    assert body["title"] == VALID_PAYLOAD["title"]
    assert body["content"] == VALID_PAYLOAD["content"]
    assert body["analysis"]["greenlight_recommendation"] == "needs_review"


def test_get_submission_not_found_returns_404(client):
    r = client.get("/submissions/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404


# ── GET /submissions/{id}/similar ─────────────────────────────────────────────

def _create_submissions(client, count):
    ids = []
    for i in range(count):
        p = {**VALID_PAYLOAD, "title": f"Film {i}", "content": VALID_PAYLOAD["content"] + f" variation {i}"}
        ids.append(client.post("/submissions/", json=p).json()["submission_id"])
    return ids


def test_similar_submissions_success(client):
    ids = _create_submissions(client, 3)
    r = client.get(f"/submissions/{ids[0]}/similar")
    assert r.status_code == 200
    results = r.json()
    assert isinstance(results, list)
    assert all(item["submission_id"] != ids[0] for item in results)
    for item in results:
        assert "submission_id" in item
        assert "title" in item
        assert "content_type" in item
        assert "similarity_score" in item


def test_similar_submissions_excludes_self(client):
    ids = _create_submissions(client, 3)
    r = client.get(f"/submissions/{ids[0]}/similar")
    assert r.status_code == 200
    assert all(item["submission_id"] != ids[0] for item in r.json())


def test_similar_submissions_sorted_descending(client):
    ids = _create_submissions(client, 4)
    r = client.get(f"/submissions/{ids[0]}/similar")
    assert r.status_code == 200
    scores = [item["similarity_score"] for item in r.json()]
    assert scores == sorted(scores, reverse=True)


def test_similar_submissions_not_found(client):
    r = client.get("/submissions/nonexistent_id/similar")
    assert r.status_code == 404


def test_similar_submissions_no_embedding(client_and_db):
    test_client, TestingSession = client_and_db
    db = TestingSession()
    try:
        sub = SubmissionModel(
            title="No Embedding",
            content="This submission has no embedding.",
            content_hash="aabbcc" + "0" * 58,
            status="completed",
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
        sid = sub.submission_id
    finally:
        db.close()

    r = test_client.get(f"/submissions/{sid}/similar")
    assert r.status_code == 400


def test_similar_submissions_limit(client):
    ids = _create_submissions(client, 6)
    r = client.get(f"/submissions/{ids[0]}/similar?limit=2")
    assert r.status_code == 200
    assert len(r.json()) <= 2


def test_similar_submissions_limit_default_is_five(client):
    ids = _create_submissions(client, 8)
    r = client.get(f"/submissions/{ids[0]}/similar")
    assert r.status_code == 200
    assert len(r.json()) <= 5
