from abc import ABC, abstractmethod

from sqlalchemy.orm import Session

from app.models import Character, Submission, SubmissionCharacter


class CharacterMatcher(ABC):
    @abstractmethod
    def match_submission(self, db: Session, submission: Submission) -> list[dict]:
        pass


class RuleBasedCharacterMatcher(CharacterMatcher):
    def __init__(self, minimum_confidence: int = 70):
        self.minimum_confidence = minimum_confidence

    def match_submission(self, db: Session, submission: Submission) -> list[dict]:
        characters = db.query(Character).all()
        matches = []
        searchable_text = self._build_searchable_text(submission)

        for character in characters:
            score, reasons = self._score_character_match(
                character=character,
                searchable_text=searchable_text
            )

            if score < self.minimum_confidence:
                continue

            existing_match = (
                db.query(SubmissionCharacter)
                .filter(
                    SubmissionCharacter.submission_id == submission.submission_id,
                    SubmissionCharacter.character_id == character.character_id,
                )
                .first()
            )

            if existing_match:
                continue

            match = SubmissionCharacter(
                submission_id=submission.submission_id,
                character_id=character.character_id,
                confidence_score=score,
                match_reason="; ".join(reasons),
            )

            db.add(match)

            matches.append(
                {
                    "submission_id": submission.submission_id,
                    "character_id": character.character_id,
                    "character_name": character.name,
                    "confidence_score": score,
                    "match_reason": "; ".join(reasons),
                }
            )

        db.commit()
        return matches

    def _build_searchable_text(self, submission: Submission) -> str:
        parts = [
            submission.title or "",
            submission.content or "",
            submission.target_audience or "",
            submission.content_type or "",
        ]

        if submission.metadata_json:
            tags = submission.metadata_json.get("tags", [])
            campaign_goal = submission.metadata_json.get("campaign_goal", "")
            source = submission.metadata_json.get("source", "")

            parts.extend(tags)
            parts.append(campaign_goal)
            parts.append(source)

        return " ".join(parts).lower()

    def _score_character_match(
        self,
        character: Character,
        searchable_text: str
    ) -> tuple[int, list[str]]:
        score = 0
        reasons = []

        character_name = (character.name or "").lower()

        if character_name and character_name in searchable_text:
            score += 50
            reasons.append(f"Character name '{character.name}' appears in submission")

        for alias in character.aliases or []:
            alias_text = alias.lower()
            if alias_text and alias_text in searchable_text:
                score += 35
                reasons.append(f"Alias '{alias}' appears in submission")

        for trait in character.visual_traits or []:
            trait_text = trait.lower()
            if trait_text and trait_text in searchable_text:
                score += 20
                reasons.append(f"Visual trait '{trait}' appears in submission")

        franchise = (character.franchise or "").lower()

        if franchise and franchise in searchable_text:
            score += 25
            reasons.append(f"Franchise '{character.franchise}' appears in submission")

        return min(score, 100), reasons