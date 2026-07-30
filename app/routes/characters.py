from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Character, Submission, SubmissionCharacter
from app.schemas import CharacterCreate, CharacterMatchCreate
from app.services.character_service import (
    list_characters as list_characters_service,
)

router = APIRouter(prefix="/characters", tags=["Characters"])


@router.post("/")
def create_character(character: CharacterCreate):
    db: Session = SessionLocal()

    try:
        existing_character = db.query(Character).filter(
            Character.name == character.name,
            Character.franchise == character.franchise,
        ).first()

        if existing_character:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Character already exists",
                    "character_id": existing_character.character_id,
                    "name": existing_character.name,
                    "franchise": existing_character.franchise,
                },
            )

        db_character = Character(
            name=character.name,
            franchise=character.franchise,
            description=character.description,
            aliases=character.aliases,
            visual_traits=character.visual_traits,
            reference_asset_urls=[
                str(url)
                for url in character.reference_asset_urls
            ],
        )

        db.add(db_character)
        db.commit()
        db.refresh(db_character)

        return {
            "character_id": db_character.character_id,
            "name": db_character.name,
            "franchise": db_character.franchise,
        }

    finally:
        db.close()


@router.get("/")
def list_characters():
    db: Session = SessionLocal()

    try:
        characters = list_characters_service(db)

        return [
            {
                "character_id": character.character_id,
                "name": character.name,
                "franchise": character.franchise,
            }
            for character in characters
        ]

    finally:
        db.close()


@router.post("/matches")
def create_character_match(match: CharacterMatchCreate):
    db: Session = SessionLocal()

    try:
        submission = db.query(Submission).filter(
            Submission.submission_id == match.submission_id
        ).first()

        if not submission:
            raise HTTPException(
                status_code=404,
                detail="Submission not found",
            )

        character = db.query(Character).filter(
            Character.character_id == match.character_id
        ).first()

        if not character:
            raise HTTPException(
                status_code=404,
                detail="Character not found",
            )

        existing_match = db.query(SubmissionCharacter).filter(
            SubmissionCharacter.submission_id == match.submission_id,
            SubmissionCharacter.character_id == match.character_id,
        ).first()

        if existing_match:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Character match already exists",
                    "submission_id": existing_match.submission_id,
                    "character_id": existing_match.character_id,
                },
            )

        db_match = SubmissionCharacter(
            submission_id=match.submission_id,
            character_id=match.character_id,
            confidence_score=match.confidence_score,
            match_reason=match.match_reason,
        )

        db.add(db_match)
        db.commit()
        db.refresh(db_match)

        return {
            "submission_id": db_match.submission_id,
            "character_id": db_match.character_id,
            "confidence_score": db_match.confidence_score,
            "match_reason": db_match.match_reason,
        }

    finally:
        db.close()


@router.get("/{character_id}/submissions")
def get_character_submissions(character_id: str):
    db: Session = SessionLocal()

    try:
        character = db.query(Character).filter(
            Character.character_id == character_id
        ).first()

        if not character:
            raise HTTPException(
                status_code=404,
                detail="Character not found",
            )

        matches = db.query(SubmissionCharacter).filter(
            SubmissionCharacter.character_id == character_id
        ).all()

        enriched_matches = []

        for match in matches:
            submission = db.query(Submission).filter(
                Submission.submission_id == match.submission_id
            ).first()

            if submission:
                enriched_matches.append(
                    {
                        "submission_id": submission.submission_id,
                        "title": submission.title,
                        "content_type": submission.content_type,
                        "target_audience": submission.target_audience,
                        "status": submission.status,
                        "confidence_score": match.confidence_score,
                        "match_reason": match.match_reason,
                    }
                )

        return {
            "character_id": character.character_id,
            "name": character.name,
            "franchise": character.franchise,
            "matches": enriched_matches,
        }

    finally:
        db.close()