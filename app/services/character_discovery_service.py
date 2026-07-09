from typing import Any

import anthropic
from pydantic import BaseModel, Field


_DISCOVERY_PROMPT = """You are helping a media production team identify likely character references in a creative submission.

Your job is to extract possible character identities from the submission.

Look for:
- Explicit character names
- Aliases or nicknames
- Franchise references
- Distinctive visual traits
- Recurring identity clues

Return only characters that appear meaningfully connected to the submission.
Do not invent characters that are not supported by the text."""


class CharacterDiscoveryCandidate(BaseModel):
    name: str = Field(..., description="Likely character name or identity")
    confidence_score: int = Field(..., ge=0, le=100)
    reason: str


class CharacterDiscoveryResult(BaseModel):
    candidates: list[CharacterDiscoveryCandidate] = Field(default_factory=list)


class ClaudeCharacterDiscoveryService:
    def __init__(self, model: str = "claude-haiku-4-5-20251001"):
        self.model = model
        self.name = f"claude-character-discovery/{model}"
        self._client = anthropic.Anthropic()

    def discover_candidates(self, submission: dict[str, Any]) -> dict[str, Any]:
        response = self._client.messages.parse(
            model=self.model,
            max_tokens=1024,
            system=_DISCOVERY_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": self._build_prompt(submission),
                }
            ],
            output_format=CharacterDiscoveryResult,
        )

        if response.parsed_output is None:
            raise RuntimeError("Claude refused to discover character candidates.")

        return response.parsed_output.model_dump()

    def _build_prompt(self, submission: dict[str, Any]) -> str:
        lines = [
            f"Title: {submission.get('title', '')}",
            f"Content:\n{submission.get('content', '')}",
        ]

        if submission.get("target_audience"):
            lines.append(f"Target Audience: {submission['target_audience']}")

        if submission.get("content_type"):
            lines.append(f"Content Type: {submission['content_type']}")

        metadata = submission.get("metadata") or {}

        if metadata.get("tags"):
            lines.append(f"Tags: {', '.join(metadata['tags'])}")

        if metadata.get("campaign_goal"):
            lines.append(f"Campaign Goal: {metadata['campaign_goal']}")

        if metadata.get("source"):
            lines.append(f"Source: {metadata['source']}")

        return "\n\n".join(lines)