"""
Agent 3: OwnershipVerificationAgent

Owns private ownership verification end to end:
- Uses finder-supplied `private_details` (never publicly visible) and
  non-overlapping attributes to generate 1-3 challenge questions without leaking answers.
- Scales question rigor inversely with match score and contradiction presence.
- Grades claimant answers using hybrid deterministic semantic/lexical checks +
  optional LLM judgment (never treats an LLM score alone as definitive proof).
- Escalates suspicious, contradictory, or ambiguous cases to Admin review.
- On verification pass, transitions match to `awaiting_admin_approval` so a human
  admin can approve the final handover.
"""
from typing import Any, Dict, List, Optional

from app.agents.base import Agent
from app.models import (
    AuditLog,
    FoundItem,
    LostItem,
    Match,
    VerificationAttempt,
    VerificationQuestion,
)
from app.services.verification import generate_verification_questions, grade_answer


class OwnershipVerificationAgent(Agent):
    name = "OwnershipVerificationAgent"

    def _question_count(self, match: Match) -> int:
        conf = float(match.confidence_score)
        has_contradictions = bool(match.contradictory_evidence)
        if has_contradictions:
            return 3
        if conf >= 0.85:
            return 2 if True else 1  # Ask at least 2 when private details allow, or 1 if only 1 detail
        if conf >= 0.65:
            return 2
        return 3

    def start(self, match: Match, found_item: FoundItem, investigation_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Return existing active verification questions if already generated for this match,
        unless match has no questions yet. (Prevents accidental wipe on page view!)
        """
        existing = (
            self.db.query(VerificationQuestion)
            .filter(VerificationQuestion.match_id == match.id)
            .order_by(VerificationQuestion.id.asc())
            .all()
        )
        if existing:
            return self._serialize_questions(existing)

        lost_item = self.db.query(LostItem).filter(LostItem.id == match.lost_item_id).first()
        n = self._question_count(match)

        lost_report = {
            "item_name": lost_item.item_name if lost_item else "",
            "description": lost_item.description if lost_item else "",
            "brand": lost_item.brand if lost_item else "",
            "color": lost_item.color if lost_item else "",
            "location": lost_item.location_lost if lost_item else "",
            "private_details": lost_item.private_details if lost_item else "",
        }
        found_report = {
            "item_name": found_item.item_name,
            "description": found_item.description,
            "brand": found_item.brand,
            "color": found_item.color,
            "location": found_item.location_found,
            "private_details": found_item.private_details,
        }

        generated = generate_verification_questions(lost_report=lost_report, found_report=found_report, n=n)

        saved_rows: List[VerificationQuestion] = []
        for q in generated:
            vq = VerificationQuestion(
                match_id=match.id,
                question=q["question"],
                ground_truth_hint=q.get("ground_truth", ""),
                detail_source=q.get("detail_source", "private_details"),
            )
            self.db.add(vq)
            self.db.flush()
            saved_rows.append(vq)

        match.status = "verifying"
        self.log_decision(
            investigation_id=investigation_id or match.investigation_id,
            user_id=lost_item.user_id if lost_item else None,
            stage="VERIFY",
            subject_type="match",
            subject_id=match.id,
            decision=f"generated_{len(saved_rows)}_private_questions",
            reasoning=(
                f"Prepared {len(saved_rows)} private ownership question(s) from protected finder details "
                f"(hybrid score={float(match.confidence_score):.2f})."
            ),
            confidence=float(match.confidence_score),
            extra={"question_count": len(saved_rows)},
        )
        self.db.commit()
        return self._serialize_questions(saved_rows)

    def _serialize_questions(self, questions: List[VerificationQuestion]) -> List[Dict[str, Any]]:
        result = []
        for q in questions:
            latest = (
                self.db.query(VerificationAttempt)
                .filter(VerificationAttempt.question_id == q.id)
                .order_by(VerificationAttempt.id.desc())
                .first()
            )
            result.append(
                {
                    "question_id": q.id,
                    "question": q.question,
                    "answered": latest is not None,
                    "latest_is_correct": latest.is_correct if latest else None,
                    "latest_explanation": latest.explanation if latest else None,
                }
            )
        return result

    def submit_answer(
        self,
        match: Match,
        question: VerificationQuestion,
        answer: str,
        user_id: int,
    ) -> Dict[str, Any]:
        lost_item = self.db.query(LostItem).filter(LostItem.id == match.lost_item_id).first()

        # Check attempt count on this question to prevent brute-force guessing
        prior_attempts = (
            self.db.query(VerificationAttempt)
            .filter(VerificationAttempt.question_id == question.id)
            .count()
        )
        if prior_attempts >= 3:
            match.status = "escalated"
            self.log_decision(
                investigation_id=match.investigation_id,
                user_id=user_id,
                stage="ESCALATE",
                subject_type="match",
                subject_id=match.id,
                decision="escalated_excessive_attempts",
                reasoning="Claimant exceeded 3 attempts on a verification question — escalated for administrator review.",
                confidence=0.9,
            )
            self.db.add(
                AuditLog(
                    actor_user_id=user_id,
                    action="verification_escalated_excessive_attempts",
                    target_type="match",
                    target_id=match.id,
                    details={"question_id": question.id, "attempts": prior_attempts},
                )
            )
            self.db.commit()
            return {
                "correct": False,
                "confidence": 0.9,
                "decision": "escalate",
                "all_passed": False,
                "status": match.status,
                "explanation": "Maximum attempts reached; case escalated for administrator review.",
            }

        grading = grade_answer(
            question.question,
            question.ground_truth_hint or "",
            answer,
        )
        correct = bool(grading.get("correct", False))
        confidence = float(grading.get("confidence", 0.0))

        attempt = VerificationAttempt(
            question_id=question.id,
            user_id=user_id,
            submitted_answer=answer,
            is_correct=correct,
            ai_confidence=confidence,
            grading_method=grading.get("grading_method", "hybrid"),
            explanation=grading.get("explanation", ""),
        )
        self.db.add(attempt)
        self.db.flush()

        all_questions = (
            self.db.query(VerificationQuestion)
            .filter(VerificationQuestion.match_id == match.id)
            .all()
        )
        latest_outcomes = []
        for q in all_questions:
            latest = (
                self.db.query(VerificationAttempt)
                .filter(VerificationAttempt.question_id == q.id)
                .order_by(VerificationAttempt.id.desc())
                .first()
            )
            latest_outcomes.append(latest)

        answered = [o for o in latest_outcomes if o is not None]
        all_passed = len(answered) == len(all_questions) and all(o.is_correct for o in answered)

        borderline = (
            not correct
            and 0.35 <= confidence <= 0.62
        )

        # Count total failed attempts across this match for suspicious/brute-force detection
        total_wrong = sum(
            self.db.query(VerificationAttempt)
            .filter(VerificationAttempt.question_id == q.id, VerificationAttempt.is_correct == False)  # noqa: E712
            .count()
            for q in all_questions
        )

        if all_passed:
            match.status = "awaiting_admin_approval"
            decision = "request_human_approval"
            stage = "REQUEST_HUMAN_APPROVAL"
            reasoning = (
                "Claimant passed all private ownership verification questions; "
                "escalated to Administrator Handover Approval queue."
            )
        elif total_wrong >= 2 and not correct:
            match.status = "rejected"
            decision = "reject_verification_failed"
            stage = "COMPLETE"
            reasoning = (
                f"Multiple incorrect answers ({total_wrong} failed attempt(s)) against protected finder details; "
                "claim rejected and logged for audit."
            )
            if lost_item:
                lost_item.is_suspicious = total_wrong >= 3
                if total_wrong >= 3:
                    lost_item.suspicious_reason = "Repeated failed ownership verification attempts."
            self.db.add(
                AuditLog(
                    actor_user_id=user_id,
                    action="verification_rejected",
                    target_type="match",
                    target_id=match.id,
                    details={"wrong_attempts": total_wrong, "question_id": question.id},
                )
            )
        elif borderline:
            match.status = "escalated" if prior_attempts >= 1 else "verifying"
            decision = "escalate_ambiguous" if prior_attempts >= 1 else "retry_borderline_answer"
            stage = "ESCALATE" if prior_attempts >= 1 else "VERIFY"
            reasoning = (
                "Ambiguous verification response persisted on retry — escalated to admin review."
                if prior_attempts >= 1
                else "Answer is partially aligned/ambiguous — allowing one clarification retry."
            )
        elif not correct and confidence >= 0.70:
            match.status = "rejected"
            decision = "reject_incorrect_answer"
            stage = "COMPLETE"
            reasoning = "Claimant answer contradicted protected ground-truth details with high discrepancy."
            self.db.add(
                AuditLog(
                    actor_user_id=user_id,
                    action="verification_rejected",
                    target_type="match",
                    target_id=match.id,
                    details={"question_id": question.id, "confidence": confidence},
                )
            )
        else:
            decision = "awaiting_remaining_answers"
            stage = "VERIFY"
            reasoning = "Recorded answer; awaiting responses to remaining verification question(s)."

        self.log_decision(
            investigation_id=match.investigation_id,
            user_id=user_id,
            stage=stage,
            subject_type="match",
            subject_id=match.id,
            decision=decision,
            reasoning=reasoning,
            observation=grading.get("explanation", ""),
            confidence=confidence,
            extra={
                "question_id": question.id,
                "correct": correct,
                "grading_method": grading.get("grading_method"),
            },
        )
        self.db.commit()

        return {
            "correct": correct,
            "confidence": confidence,
            "decision": decision,
            "all_passed": all_passed,
            "status": match.status,
            "explanation": grading.get("explanation", ""),
        }
