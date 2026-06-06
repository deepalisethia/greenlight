import uuid

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text
from sqlalchemy.sql import func

from app.database import Base


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, index=True)

    submission_id = Column(
        String(36),
        unique=True,
        index=True,
        default=lambda: str(uuid.uuid4()),
        nullable=False
    )

    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    target_audience = Column(String(255), nullable=True)
    content_type = Column(String(100), nullable=True)

    content_hash = Column(String(64), unique=True, index=True, nullable=False)

    metadata_json = Column(JSON, nullable=True)
    analysis_json = Column(JSON, nullable=True)

    processing_tier = Column(String(50), nullable=True)
    provider_used = Column(String(100), nullable=True)
    status = Column(String(50), default="queued", nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())