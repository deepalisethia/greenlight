"""
End-to-end API tests.

Uses an in-memory SQLite DB and a patched analyze_submission so no real
Claude calls are made. Each test function gets a fresh database via the
client fixture.
"""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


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
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSession = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # Redirect route-level SessionLocal usage to the in-memory test database.
    with (
        patch("app.routes.submissions.SessionLocal", TestingSession),
        patch("app.routes.characters.SessionLocal", TestingSession),
        patch(
            "app.routes.submissions.analyze_submission",
            return_value=(MOCK_ANALYSIS, "fast", "mock_provider"),
        ),
    ):
        yield TestClient(app)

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
    "content": (
        "A weary detective in a rain-soaked megacity discovers that the AI "
        "managing the city's power grid has developed emotions and is secretly "
        "sabotaging blackouts to protect the residents it has grown to love."
    ),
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

    # Background tasks run synchronously when using TestClient.
    r2 = client.get(f"/submissions/{body['submission_id']}")

    assert r2.status_code == 200

    completed = r2.json()

    assert completed["status"] == "completed"
    assert completed["processing_tier"] == "fast"
    assert completed["provider_used"] == "mock_provider"
    assert (
        completed["analysis"]["greenlight_recommendation"]
        == "needs_review"
    )


def test_create_submission_minimal(client):
    r = client.post(
        "/submissions/",
        json={
            "title": "Bare Minimum",
            "content": (
                "A story about a person who does the bare minimum every "
                "single day."
            ),
        },
    )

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

    upper_payload = {
        **VALID_PAYLOAD,
        "title": VALID_PAYLOAD["title"].upper(),
    }

    r = client.post("/submissions/", json=upper_payload)

    assert r.status_code == 409


def test_create_submission_missing_title_returns_422(client):
    r = client.post(
        "/submissions/",
        json={
            "content": "Some content here that is long enough.",
        },
    )

    assert r.status_code == 422


def test_create_submission_content_too_short_returns_422(client):
    r = client.post(
        "/submissions/",
        json={
            "title": "Short",
            "content": "Too short.",
        },
    )

    assert r.status_code == 422


def test_create_submission_title_too_long_returns_422(client):
    r = client.post(
        "/submissions/",
        json={
            "title": "X" * 256,
            "content": (
                "Valid content that is definitely long enough to pass "
                "validation."
            ),
        },
    )

    assert r.status_code == 422


def test_create_submission_too_many_tags_returns_422(client):
    r = client.post(
        "/submissions/",
        json={
            **VALID_PAYLOAD,
            "metadata": {
                "tags": [f"tag{i}" for i in range(25)],
            },
        },
    )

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
        {
            **VALID_PAYLOAD,
            "title": f"Film {i}",
            "content": f"{VALID_PAYLOAD['content']} ({i})",
        }
        for i in range(5)
    ]

    for payload in payloads:
        client.post("/submissions/", json=payload)

    r = client.get("/submissions/?limit=3")

    assert r.status_code == 200
    assert len(r.json()) == 3


def test_list_submissions_pagination_offset(client):
    payloads = [
        {
            **VALID_PAYLOAD,
            "title": f"Film {i}",
            "content": f"{VALID_PAYLOAD['content']} ({i})",
        }
        for i in range(5)
    ]

    for payload in payloads:
        client.post("/submissions/", json=payload)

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
    created = client.post(
        "/submissions/",
        json=VALID_PAYLOAD,
    ).json()

    submission_id = created["submission_id"]

    r = client.delete(f"/submissions/{submission_id}")

    assert r.status_code == 204
    assert r.content == b""


def test_delete_removes_from_list(client):
    created = client.post(
        "/submissions/",
        json=VALID_PAYLOAD,
    ).json()

    submission_id = created["submission_id"]

    client.delete(f"/submissions/{submission_id}")

    items = client.get("/submissions/").json()

    assert all(
        item["submission_id"] != submission_id
        for item in items
    )


def test_delete_allows_resubmit(client):
    client.post("/submissions/", json=VALID_PAYLOAD)

    submission_id = client.get(
        "/submissions/"
    ).json()[0]["submission_id"]

    client.delete(f"/submissions/{submission_id}")

    r = client.post("/submissions/", json=VALID_PAYLOAD)

    assert r.status_code == 202


def test_delete_not_found_returns_404(client):
    r = client.delete(
        "/submissions/00000000-0000-0000-0000-000000000000"
    )

    assert r.status_code == 404


def test_delete_twice_returns_404(client):
    created = client.post(
        "/submissions/",
        json=VALID_PAYLOAD,
    ).json()

    submission_id = created["submission_id"]

    client.delete(f"/submissions/{submission_id}")

    r = client.delete(f"/submissions/{submission_id}")

    assert r.status_code == 404


# ── GET /submissions/{id} ─────────────────────────────────────────────────────

def test_get_submission_by_id(client):
    created = client.post(
        "/submissions/",
        json=VALID_PAYLOAD,
    ).json()

    submission_id = created["submission_id"]

    r = client.get(f"/submissions/{submission_id}")

    assert r.status_code == 200

    body = r.json()

    assert body["submission_id"] == submission_id
    assert body["title"] == VALID_PAYLOAD["title"]
    assert body["content"] == VALID_PAYLOAD["content"]
    assert (
        body["analysis"]["greenlight_recommendation"]
        == "needs_review"
    )


def test_get_submission_not_found_returns_404(client):
    r = client.get(
        "/submissions/00000000-0000-0000-0000-000000000000"
    )

    assert r.status_code == 404

# ── POST /characters/ ────────────────────────────────────────────────────────

VALID_CHARACTER = {
    "name": "Mocha",
    "franchise": "Brew & Crew",
    "description": "A curious café adventurer.",
    "aliases": ["Mo"],
    "visual_traits": ["brown jacket", "coffee cup"],
    "reference_asset_urls": [],
}


def test_create_character_success(client):
    response = client.post("/characters/", json=VALID_CHARACTER)

    assert response.status_code == 200

    body = response.json()

    assert "character_id" in body
    assert body["name"] == VALID_CHARACTER["name"]
    assert body["franchise"] == VALID_CHARACTER["franchise"]

def test_list_characters_returns_created_character(client):
    client.post("/characters/", json=VALID_CHARACTER)

    response = client.get("/characters/")

    assert response.status_code == 200

    characters = response.json()

    assert len(characters) == 1
    assert characters[0]["name"] == VALID_CHARACTER["name"]
    assert characters[0]["franchise"] == VALID_CHARACTER["franchise"]


def test_create_duplicate_character_returns_409(client):
    client.post("/characters/", json=VALID_CHARACTER)

    response = client.post("/characters/", json=VALID_CHARACTER)

    assert response.status_code == 409

    detail = response.json()["detail"]

    assert detail["message"] == "Character already exists"
    assert detail["name"] == VALID_CHARACTER["name"]
    assert detail["franchise"] == VALID_CHARACTER["franchise"]