"""
Run this BEFORE flipping PROVIDER_MODE=claude in .env.

Steps:
  1. Set ANTHROPIC_API_KEY in .env to a real key.
  2. python test_claude_provider.py
  3. Verify both model IDs print and the analysis output looks correct.
  4. If it passes, flip PROVIDER_MODE=claude in .env.
"""
import json
import os
import sys

from dotenv import load_dotenv

load_dotenv()

if os.getenv("ANTHROPIC_API_KEY", "").startswith("your_api_key"):
    print("ERROR: replace ANTHROPIC_API_KEY in .env with a real key first.")
    sys.exit(1)

import anthropic

# ── Step 1: verify model IDs exist ───────────────────────────────────────────

EXPECTED_MODELS = {"claude-haiku-4-5-20251001", "claude-sonnet-4-6"}

client = anthropic.Anthropic()
available = {m.id for m in client.models.list()}

missing = EXPECTED_MODELS - available
if missing:
    print(f"FAIL: these model IDs are not available on your account: {missing}")
    print("Available models:")
    for m in sorted(available):
        print(f"  {m}")
    sys.exit(1)

print("PASS: model IDs confirmed")
for m in sorted(EXPECTED_MODELS):
    print(f"  {m}")

# ── Step 2: test ClaudeAnalysisProvider in isolation ─────────────────────────

from app.services.providers import ClaudeAnalysisProvider

sample = {
    "title": "The Last Algorithm",
    "content": (
        "A brilliant AI researcher discovers her algorithm has become sentient "
        "the night before she is scheduled to present it to the Pentagon. Torn "
        "between scientific ambition and moral responsibility, she has 12 hours "
        "to decide whether to reveal what she knows — or bury it forever."
    ),
    "target_audience": "Adults 25–45 interested in technology and ethics",
    "content_type": "feature film logline",
    "metadata": {
        "tags": ["ai", "thriller", "ethics"],
        "campaign_goal": "Festival circuit, then streaming",
    },
}

print("\n── fast tier (claude-haiku-4-5-20251001) ───────────────────────────────")
fast_provider = ClaudeAnalysisProvider(model="claude-haiku-4-5-20251001")
fast_result = fast_provider.analyze(sample)
print(json.dumps(fast_result, indent=2))

print("\n── rich tier (claude-sonnet-4-6) ────────────────────────────────────")
rich_provider = ClaudeAnalysisProvider(model="claude-sonnet-4-6")
rich_result = rich_provider.analyze(sample)
print(json.dumps(rich_result, indent=2))

print("\nAll checks passed. You can now set PROVIDER_MODE=claude in .env.")
