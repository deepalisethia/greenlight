from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Character
from app.schemas import CharacterCreate

router = APIRouter(prefix="/characters", tags=["Characters"])


@router.post("/")
def create_character(character: CharacterCreate):
    db: Session = SessionLocal()

    try:
        existing_character = db.query(Character).filter(
            Character.name == character.name,
            Character.franchise == character.franchise
        ).first()

        if existing_character:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Character already exists",
                    "character_id": existing_character.character_id,
                    "name": existing_character.name,
                    "franchise": existing_character.franchise
                }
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
            ]
        )

        db.add(db_character)
        db.commit()
        db.refresh(db_character)

        return {
            "character_id": db_character.character_id,
            "name": db_character.name,
            "franchise": db_character.franchise
        }

    finally:
        db.close()


@router.get("/")
def list_characters():
    db: Session = SessionLocal()

    try:
        characters = db.query(Character).all()

        return [
            {
                "character_id": c.character_id,
                "name": c.name,
                "franchise": c.franchise
            }
            for c in characters
        ]

    finally:
        db.close()