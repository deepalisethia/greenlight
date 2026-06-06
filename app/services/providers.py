from abc import ABC, abstractmethod
from typing import Any

import anthropic

_SYSTEM_PROMPT = """You are a creative development analyst at a film and media production company.

Evaluate the submitted creative material — script excerpts, briefs, loglines, or pitches — and return a structured analysis that helps the team decide what to do next.

Be specific and grounded in the actual content. Do not pad with generic praise or filler.

greenlight_recommendation values:
- "advance": strong submission, ready to move forward in the pipeline
- "needs_review": promising but requires a stakeholder discussion before proceeding
- "needs_revision": clear gaps or issues that must be addressed first
- "hold": not a fit for the current pipeline, or missing too much to evaluate"""


class AnalysisProvider(ABC):
    name: str

    @abstractmethod
    def analyze(self, submission: dict[str, Any]) -> dict[str, Any]:
        ...


class ClaudeAnalysisProvider(AnalysisProvider):
    def __init__(self, model: str):
        self.model = model
        self.name = f"claude/{model}"
        self._client = anthropic.Anthropic()

    def analyze(self, submission: dict[str, Any]) -> dict[str, Any]:
        from app.schemas import AnalysisResult

        response = self._client.messages.parse(
            model=self.model,
            max_tokens=2048,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": self._build_prompt(submission)}],
            output_format=AnalysisResult,
        )

        if response.parsed_output is None:
            raise RuntimeError("Claude refused to analyze this submission.")

        return response.parsed_output.model_dump()

    def _build_prompt(self, submission: dict[str, Any]) -> str:
        lines = [
            f"Title: {submission['title']}",
            f"Content:\n{submission['content']}",
        ]
        if submission.get("target_audience"):
            lines.append(f"Target Audience: {submission['target_audience']}")
        if submission.get("content_type"):
            lines.append(f"Content Type: {submission['content_type']}")
        meta = submission.get("metadata") or {}
        if meta.get("tags"):
            lines.append(f"Tags: {', '.join(meta['tags'])}")
        if meta.get("campaign_goal"):
            lines.append(f"Campaign Goal: {meta['campaign_goal']}")
        return "\n\n".join(lines)


class MockAnalysisProvider(AnalysisProvider):
    name = "mock_provider"

    def analyze(self, submission: dict[str, Any]) -> dict[str, Any]:
        content = submission.get("content", "")
        title = submission.get("title", "")

        return {
            "content_classification": self._classify_content(submission),
            "themes": self._extract_themes(content),
            "target_audience_interpretation": submission.get("target_audience") or "General audience",
            "strengths": [
                "Clear creative concept",
                "Has enough information for an initial review"
            ],
            "opportunities": [
                "Add more detail about tone, visual style, and desired emotional response"
            ],
            "risks_or_ambiguities": self._find_risks(content, title),
            "recommended_next_actions": [
                "Review with creative lead",
                "Clarify missing audience or campaign details",
                "Decide whether this should move to a richer analysis pass"
            ],
            "greenlight_recommendation": self._recommend_next_step(content)
        }

    def _classify_content(self, submission: dict[str, Any]) -> str:
        content_type = submission.get("content_type")
        if content_type:
            return content_type
        return "creative_submission"

    def _extract_themes(self, content: str) -> list[str]:
        themes = []
        lowered = content.lower()
        if "family" in lowered:
            themes.append("family")
        if "adventure" in lowered:
            themes.append("adventure")
        if "friendship" in lowered:
            themes.append("friendship")
        if "future" in lowered or "technology" in lowered:
            themes.append("future / technology")
        if "ai" in lowered or "algorithm" in lowered:
            themes.append("artificial intelligence")
        if "studio" in lowered or "animation" in lowered:
            themes.append("studio / animation")
        if not themes:
            themes.append("general creative concept")
        return themes

    def _find_risks(self, content: str, title: str) -> list[str]:
        risks = []
        if len(content) < 100:
            risks.append("Submission is brief and may need more detail")
        if not title:
            risks.append("Title is missing")
        if not risks:
            risks.append("No major risks identified in the initial mock analysis")
        return risks

    def _recommend_next_step(self, content: str) -> str:
        if len(content) < 100:
            return "needs_revision"
        if len(content) > 500:
            return "advance"
        return "needs_review"
