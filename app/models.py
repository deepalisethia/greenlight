import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.database import Base


def generate_submission_id():
    return f"sub_{uuid.uuid4()}"


def generate_character_id():
    return f"char_{uuid.uuid4()}"


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, index=True)

    submission_id = Column(
        String(50),
        unique=True,
        index=True,
        default=generate_submission_id,
        nullable=False
    )

    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    target_audience = Column(String(255), nullable=True)
    content_type = Column(String(100), nullable=True)

    content_hash = Column(String(64), unique=True, index=True, nullable=False)

    metadata_json = Column(JSON, nullable=True)
    analysis_json = Column(JSON, nullable=True)
    embedding_json = Column(JSON, nullable=True)
    embedding_model = Column(String(100), nullable=True)

    processing_tier = Column(String(50), nullable=True)
    provider_used = Column(String(100), nullable=True)
    status = Column(String(50), default="queued", nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Character(Base):
    __tablename__ = "characters"

    id = Column(Integer, primary_key=True, index=True)

    character_id = Column(
        String(50),
        unique=True,
        index=True,
        default=generate_character_id,
        nullable=False
    )

    name = Column(String(255), nullable=False, index=True)
    franchise = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)

    aliases = Column(JSON, nullable=True)
    visual_traits = Column(JSON, nullable=True)
    reference_asset_urls = Column(JSON, nullable=True)
    embedding_json = Column(JSON, nullable=True)
    embedding_model = Column(String(100), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SubmissionCharacter(Base):
    __tablename__ = "submission_characters"

    id = Column(Integer, primary_key=True, index=True)

    submission_id = Column(
        String(50),
        ForeignKey("submissions.submission_id"),
        nullable=False,
        index=True
    )

    character_id = Column(
        String(50),
        ForeignKey("characters.character_id"),
        nullable=False,
        index=True
    )

    confidence_score = Column(Integer, nullable=True)
    match_reason = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())