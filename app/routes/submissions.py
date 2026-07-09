import hashlib
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.models import Character, Submission, SubmissionCharacter
from app.schemas import (
    SubmissionAcceptedResponse,
    SubmissionCreate,
    SubmissionListItem,
    SubmissionResponse,
)
from app.services.analysis_service import analyze_submission
from app.services.embedding_service import generate_embedding
from app.services.similarity_service import find_similar_submissions
from app.services.character_matching_service import ClaudeGuidedCharacterMatcher

router = APIRouter(prefix="/submissions", tags=["submissions"])

logger = logging.getLogger(__name__)


def build_content_hash(title: str, content: str) -> str:
    normalized = f"{title.strip().lower()}:{content.strip().lower()}"
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def run_analysis(submission_id: str, submission_data: dict) -> None:
    db = SessionLocal()

    try:
        analysis, tier, provider = analyze_submission(submission_data)

        db.query(Submission).filter(
            Submission.submission_id == submission_id
        ).update({
            "analysis_json": analysis,
            "processing_tier": tier,
            "provider_used": provider,
            "status": "completed",
        })

        db.commit()

        logger.info(
            "Analysis completed: submission_id=%s tier=%s provider=%s",
            submission_id,
            tier,
            provider,
        )

        submission = (
            db.query(Submission)
            .filter(Submission.submission_id == submission_id)
            .first()
        )

        if submission:
            matcher = ClaudeGuidedCharacterMatcher()
            matches = matcher.match_submission(db, submission)

            logger.info(
                "Character auto-matching completed: submission_id=%s matches=%d",
                submission_id,
                len(matches),
            )

    except Exception as exc:
        logger.error(
            "Analysis failed: submission_id=%s error=%s",
            submission_id,
            exc
        )

        db.query(Submission).filter(
            Submission.submission_id == submission_id
        ).update({"status": "failed"})

        db.commit()

    finally:
        db.close()


@router.post("/", response_model=SubmissionAcceptedResponse, status_code=202)
def create_submission(
    submission: SubmissionCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    logger.info("Submission received: title=%s", submission.title)

    content_hash = build_content_hash(submission.title, submission.content)

    existing_submission = (
        db.query(Submission)
        .filter(Submission.content_hash == content_hash)
        .first()
    )

    if existing_submission:
        logger.warning(
            "Duplicate submission detected: submission_id=%s",
            existing_submission.submission_id,
        )
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Duplicate submission detected",
                "submission_id": existing_submission.submission_id,
                "status": existing_submission.status,
            },
        )

    submission_data = submission.model_dump(mode="json")

    db_submission = Submission(
        title=submission_data["title"],
        content=submission_data["content"],
        target_audience=submission_data.get("target_audience"),
        content_type=submission_data.get("content_type"),
        metadata_json=submission_data.get("metadata"),
        content_hash=content_hash,
        status="processing",
    )

    embedding_result = generate_embedding(db_submission.content)
    db_submission.embedding_json = embedding_result["embedding"]
    db_submission.embedding_model = embedding_result["model"]

    db.add(db_submission)
    db.commit()
    db.refresh(db_submission)

    logger.info("Submission accepted: submission_id=%s", db_submission.submission_id)

    background_tasks.add_task(run_analysis, db_submission.submission_id, submission_data)

    return {
        "submission_id": db_submission.submission_id,
        "status": db_submission.status,
    }


@router.get("/", response_model=list[SubmissionListItem])
def list_submissions(
    db: Session = Depends(get_db),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    logger.info("Listing submissions: limit=%d offset=%d", limit, offset)

    submissions = (
        db.query(Submission)
        .order_by(Submission.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return [
        {
            "submission_id": submission.submission_id,
            "title": submission.title,
            "content_type": submission.content_type,
            "target_audience": submission.target_audience,
            "processing_tier": submission.processing_tier,
            "provider_used": submission.provider_used,
            "status": submission.status,
            "created_at": submission.created_at,
        }
        for submission in submissions
    ]


@router.delete("/{submission_id}", status_code=204)
def delete_submission(
    submission_id: str,
    db: Session = Depends(get_db)
):
    logger.info("Deleting submission: submission_id=%s", submission_id)

    submission = (
        db.query(Submission)
        .filter(Submission.submission_id == submission_id)
        .first()
    )

    if not submission:
        logger.warning("Submission not found: submission_id=%s", submission_id)
        raise HTTPException(status_code=404, detail="Submission not found")

    db.delete(submission)
    db.commit()

    logger.info("Submission deleted: submission_id=%s", submission_id)
    return Response(status_code=204)


@router.get("/{submission_id}/characters")
def get_submission_characters(
    submission_id: str,
    db: Session = Depends(get_db)
):
    logger.info(
        "Retrieving characters for submission: submission_id=%s",
        submission_id
    )

    submission = (
        db.query(Submission)
        .filter(Submission.submission_id == submission_id)
        .first()
    )

    if not submission:
        raise HTTPException(
            status_code=404,
            detail="Submission not found"
        )

    matches = (
        db.query(SubmissionCharacter)
        .filter(SubmissionCharacter.submission_id == submission_id)
        .all()
    )

    enriched_matches = []

    for match in matches:
        character = (
            db.query(Character)
            .filter(Character.character_id == match.character_id)
            .first()
        )

        if character:
            enriched_matches.append(
                {
                    "character_id": character.character_id,
                    "name": character.name,
                    "franchise": character.franchise,
                    "confidence_score": match.confidence_score,
                    "match_reason": match.match_reason,
                }
            )

    return {
        "submission_id": submission.submission_id,
        "title": submission.title,
        "content_type": submission.content_type,
        "characters": enriched_matches,
    }


@router.get("/{submission_id}/similar")
def get_similar_submissions(
    submission_id: str,
    db: Session = Depends(get_db),
    limit: int = Query(default=5, ge=1, le=50),
):
    submission = (
        db.query(Submission)
        .filter(Submission.submission_id == submission_id)
        .first()
    )

    if not submission:
        raise HTTPException(status_code=404, detail="Submission not found")

    if not submission.embedding_json:
        raise HTTPException(status_code=400, detail="Submission has no embedding")

    results = find_similar_submissions(db, submission.embedding_json, limit=limit + 1)

    return [
        {
            "submission_id": r["submission"].submission_id,
            "title": r["submission"].title,
            "content_type": r["submission"].content_type,
            "similarity_score": r["score"],
        }
        for r in results
        if r["submission"].submission_id != submission_id
    ][:limit]


@router.get("/{submission_id}", response_model=SubmissionResponse)
def get_submission(
    submission_id: str,
    db: Session = Depends(get_db)
):
    logger.info(
        "Retrieving submission: submission_id=%s",
        submission_id
    )

    submission = (
        db.query(Submission)
        .filter(Submission.submission_id == submission_id)
        .first()
    )

    if not submission:
        logger.warning(
            "Submission not found: submission_id=%s",
            submission_id
        )

        raise HTTPException(
            status_code=404,
            detail="Submission not found"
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
        "created_at": submission.created_at,
    }