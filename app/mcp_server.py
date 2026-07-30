from typing import Any

from mcp.server.fastmcp import FastMCP

from app.database import SessionLocal
from app.services.submission_service import get_submission_by_id


mcp = FastMCP("Greenlight Studio")


@mcp.tool()
def get_submission(submission_id: str) -> dict[str, Any]:
    """
    Retrieve a Greenlight submission by its public submission ID.

    Use this tool when you need the submission's content, processing status,
    AI analysis, target audience, content type, or provider information.
    """
    db = SessionLocal()

    try:
        submission = get_submission_by_id(db, submission_id)

        if submission is None:
            raise ValueError(
                f"Submission not found: {submission_id}"
            )

        return {
            "submission_id": submission.submission_id,
            "title": submission.title,
            "content": submission.content,
            "target_audience": submission.target_audience,
            "content_type": submission.content_type,
            "metadata": submission.metadata_json,
            "analysis": submission.analysis_json,
            "processing_tier": submission.processing_tier,
            "provider_used": submission.provider_used,
            "status": submission.status,
            "created_at": (
                submission.created_at.isoformat()
                if submission.created_at
                else None
            ),
        }

    finally:
        db.close()


if __name__ == "__main__":
    mcp.run()