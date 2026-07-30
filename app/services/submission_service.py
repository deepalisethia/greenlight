from sqlalchemy.orm import Session

from app.models import Submission


def get_submission_by_id(
    db: Session,
    submission_id: str,
) -> Submission | None:
    return (
        db.query(Submission)
        .filter(Submission.submission_id == submission_id)
        .first()
    )