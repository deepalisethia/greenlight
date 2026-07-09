import math


def cosine_similarity(vector_a: list, vector_b: list) -> float:
    if len(vector_a) != len(vector_b):
        raise ValueError("Vectors must have the same length")

    dot = sum(a * b for a, b in zip(vector_a, vector_b))
    mag_a = math.sqrt(sum(a * a for a in vector_a))
    mag_b = math.sqrt(sum(b * b for b in vector_b))

    if mag_a == 0.0 or mag_b == 0.0:
        return 0.0

    return dot / (mag_a * mag_b)


def find_similar_submissions(db, embedding: list, limit: int = 5) -> list:
    from app.models import Submission

    candidates = (
        db.query(Submission)
        .filter(Submission.embedding_json.isnot(None))
        .all()
    )

    scored = [
        (submission, cosine_similarity(embedding, submission.embedding_json))
        for submission in candidates
    ]

    scored.sort(key=lambda x: x[1], reverse=True)

    return [
        {"submission": submission, "score": score}
        for submission, score in scored[:limit]
    ]
