import os

from dotenv import load_dotenv

from app.services.providers import ClaudeAnalysisProvider, MockAnalysisProvider

load_dotenv()

# Fast tier: low-latency, cost-efficient. Rich tier: higher reasoning quality.
_TIER_MODELS = {
    "fast": "claude-haiku-4-5-20251001",
    "rich": "claude-sonnet-4-6",
}


def analyze_submission(submission_data: dict) -> tuple[dict, str, str]:
    content = submission_data.get("content", "")
    processing_tier = "fast" if len(content) < 500 else "rich"

    provider_mode = os.getenv("PROVIDER_MODE", "mock")

    if provider_mode == "claude":
        model = _TIER_MODELS[processing_tier]
        provider = ClaudeAnalysisProvider(model=model)
    else:
        provider = MockAnalysisProvider()

    analysis = provider.analyze(submission_data)
    return analysis, processing_tier, provider.name
