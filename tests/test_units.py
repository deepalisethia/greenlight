"""
Unit tests for build_content_hash, analyze_submission, and cosine_similarity.
No DB, no HTTP, no real Claude calls.
"""
import hashlib
import math
from unittest.mock import MagicMock, patch

import pytest

from app.routes.submissions import build_content_hash
from app.services.analysis_service import analyze_submission
from app.services.similarity_service import cosine_similarity

# ── cosine_similarity ─────────────────────────────────────────────────────────

def test_identical_vectors_return_one():
    v = [1.0, 2.0, 3.0]
    assert cosine_similarity(v, v) == pytest.approx(1.0)


def test_opposite_vectors_return_minus_one():
    assert cosine_similarity([1.0, 0.0], [-1.0, 0.0]) == pytest.approx(-1.0)


def test_orthogonal_vectors_return_zero():
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)


def test_zero_vector_returns_zero():
    assert cosine_similarity([0.0, 0.0], [1.0, 2.0]) == 0.0
    assert cosine_similarity([1.0, 2.0], [0.0, 0.0]) == 0.0


def test_known_value():
    a = [1.0, 1.0]
    b = [1.0, 0.0]
    expected = 1.0 / math.sqrt(2)
    assert cosine_similarity(a, b) == pytest.approx(expected)


def test_mismatched_lengths_raise():
    with pytest.raises(ValueError):
        cosine_similarity([1.0, 2.0], [1.0])


def test_result_is_symmetric():
    a = [0.5, 0.3, 0.8]
    b = [0.1, 0.9, 0.4]
    assert cosine_similarity(a, b) == pytest.approx(cosine_similarity(b, a))


# ── build_content_hash ────────────────────────────────────────────────────────

def test_hash_is_sha256_hex():
    result = build_content_hash("Title", "Some content here.")
    assert len(result) == 64
    assert all(c in "0123456789abcdef" for c in result)


def test_hash_is_deterministic():
    assert build_content_hash("T", "C") == build_content_hash("T", "C")


def test_hash_different_inputs_differ():
    assert build_content_hash("Title A", "Content") != build_content_hash("Title B", "Content")
    assert build_content_hash("Title", "Content A") != build_content_hash("Title", "Content B")


def test_hash_case_insensitive():
    assert build_content_hash("TITLE", "CONTENT") == build_content_hash("title", "content")
    assert build_content_hash("Title", "Content") == build_content_hash("TITLE", "CONTENT")


def test_hash_strips_surrounding_whitespace():
    assert build_content_hash("  Title  ", "  Content  ") == build_content_hash("Title", "Content")


def test_hash_matches_manual_computation():
    title, content = "hello", "world"
    expected = hashlib.sha256(f"{title}:{content}".encode()).hexdigest()
    assert build_content_hash(title, content) == expected


# ── analyze_submission ────────────────────────────────────────────────────────

SHORT = "x" * 499   # 499 chars → fast tier
LONG  = "x" * 500   # 500 chars → rich tier

STUB_ANALYSIS = {"greenlight_recommendation": "needs_review"}


@pytest.fixture()
def mock_provider():
    """A provider instance whose analyze() returns STUB_ANALYSIS."""
    p = MagicMock()
    p.analyze.return_value = STUB_ANALYSIS
    p.name = "stub_provider"
    return p


# tier routing

def test_short_content_routes_to_fast_tier(mock_provider):
    with patch("app.services.analysis_service.MockAnalysisProvider", return_value=mock_provider), \
         patch.dict("os.environ", {"PROVIDER_MODE": "mock"}):
        _, tier, _ = analyze_submission({"content": SHORT})
    assert tier == "fast"


def test_long_content_routes_to_rich_tier(mock_provider):
    with patch("app.services.analysis_service.MockAnalysisProvider", return_value=mock_provider), \
         patch.dict("os.environ", {"PROVIDER_MODE": "mock"}):
        _, tier, _ = analyze_submission({"content": LONG})
    assert tier == "rich"


def test_boundary_499_is_fast(mock_provider):
    with patch("app.services.analysis_service.MockAnalysisProvider", return_value=mock_provider), \
         patch.dict("os.environ", {"PROVIDER_MODE": "mock"}):
        _, tier, _ = analyze_submission({"content": "x" * 499})
    assert tier == "fast"


def test_boundary_500_is_rich(mock_provider):
    with patch("app.services.analysis_service.MockAnalysisProvider", return_value=mock_provider), \
         patch.dict("os.environ", {"PROVIDER_MODE": "mock"}):
        _, tier, _ = analyze_submission({"content": "x" * 500})
    assert tier == "rich"


def test_missing_content_key_defaults_to_fast(mock_provider):
    with patch("app.services.analysis_service.MockAnalysisProvider", return_value=mock_provider), \
         patch.dict("os.environ", {"PROVIDER_MODE": "mock"}):
        _, tier, _ = analyze_submission({})
    assert tier == "fast"


# provider selection

def test_mock_mode_uses_mock_provider(mock_provider):
    with patch("app.services.analysis_service.MockAnalysisProvider", return_value=mock_provider), \
         patch.dict("os.environ", {"PROVIDER_MODE": "mock"}):
        analyze_submission({"content": SHORT})
    mock_provider.analyze.assert_called_once()


def test_default_mode_uses_mock_provider(mock_provider):
    with patch("app.services.analysis_service.MockAnalysisProvider", return_value=mock_provider), \
         patch.dict("os.environ", {}, clear=True):
        analyze_submission({"content": SHORT})
    mock_provider.analyze.assert_called_once()


def test_claude_mode_uses_claude_provider(mock_provider):
    with patch("app.services.analysis_service.ClaudeAnalysisProvider", return_value=mock_provider) as MockClaude, \
         patch.dict("os.environ", {"PROVIDER_MODE": "claude"}):
        analyze_submission({"content": SHORT})
    MockClaude.assert_called_once_with(model="claude-haiku-4-5-20251001")


def test_claude_mode_rich_tier_uses_sonnet(mock_provider):
    with patch("app.services.analysis_service.ClaudeAnalysisProvider", return_value=mock_provider) as MockClaude, \
         patch.dict("os.environ", {"PROVIDER_MODE": "claude"}):
        analyze_submission({"content": LONG})
    MockClaude.assert_called_once_with(model="claude-sonnet-4-6")


# return shape

def test_returns_analysis_tier_provider_tuple(mock_provider):
    with patch("app.services.analysis_service.MockAnalysisProvider", return_value=mock_provider), \
         patch.dict("os.environ", {"PROVIDER_MODE": "mock"}):
        analysis, tier, provider_name = analyze_submission({"content": SHORT})
    assert analysis == STUB_ANALYSIS
    assert tier == "fast"
    assert provider_name == "stub_provider"
