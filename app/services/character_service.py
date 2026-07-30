from sqlalchemy.orm import Session

from app.models import Character


def list_characters(db: Session) -> list[Character]:
    return db.query(Character).all()