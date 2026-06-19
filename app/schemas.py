from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


class SubmissionMetadata(BaseModel):
    tags: list[str] = Field(default_factory=list, max_length=20)
    campaign_goal: str | None = Field(default=None, max_length=255)
    asset_urls: list[HttpUrl] = Field(default_factory=list, max_length=10)
    source: str | None = Field(default=None, max_length=100)


class SubmissionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=20, max_length=10000)
    target_audience: str | None = Field(default=None, max_length=255)
    content_type: str | None = Field(default=None, max_length=100)
    metadata: SubmissionMetadata | None = None


class AnalysisResult(BaseModel):
    content_classification: str
    themes: list[str]
    target_audience_interpretation: str
    strengths: list[str]
    opportunities: list[str]
    risks_or_ambiguities: list[str]
    recommended_next_actions: list[str]
    greenlight_recommendation: Literal[
        "advance",
        "needs_review",
        "needs_revision",
        "hold"
    ]


class SubmissionAcceptedResponse(BaseModel):
    submission_id: str
    status: str


class SubmissionCreateResponse(BaseModel):
    submission_id: str
    analysis: AnalysisResult
    processing_tier: str
    provider_used: str
    status: str


class SubmissionResponse(BaseModel):
    submission_id: str
    title: str
    content: str
    target_audience: str | None = None
    content_type: str | None = None
    metadata: SubmissionMetadata | None = None
    analysis: AnalysisResult | None = None
    processing_tier: str | None = None
    provider_used: str | None = None
    status: str | None = None
    created_at: datetime | None = None


class SubmissionListItem(BaseModel):
    submission_id: str
    title: str
    content_type: str | None = None
    target_audience: str | None = None
    processing_tier: str | None = None
    provider_used: str | None = None
    status: str | None = None
    created_at: datetime | None = None


class CharacterCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    franchise: str | None = Field(default=None, max_length=255)
    description: str | None = None
    aliases: list[str] = Field(default_factory=list, max_length=20)
    visual_traits: list[str] = Field(default_factory=list, max_length=20)
    reference_asset_urls: list[HttpUrl] = Field(
        default_factory=list,
        max_length=10
    )


class CharacterResponse(BaseModel):
    character_id: str
    name: str
    franchise: str | None = None
    description: str | None = None
    aliases: list[str] = Field(default_factory=list)
    visual_traits: list[str] = Field(default_factory=list)
    reference_asset_urls: list[HttpUrl] = Field(default_factory=list)
    created_at: datetime | None = None


class CharacterMatchCreate(BaseModel):
    submission_id: str
    character_id: str
    confidence_score: int | None = Field(
        default=None,
        ge=0,
        le=100
    )
    match_reason: str | None = None


class CharacterMatchResponse(BaseModel):
    submission_id: str
    character_id: str
    confidence_score: int | None = None
    match_reason: str | None = None