"""
Central Orchestrator for FindMate.

Implements the explicit state-driven multi-agent lifecycle:
RECEIVE_GOAL -> UNDERSTAND -> PLAN -> SELECT_AGENT -> SELECT_TOOL ->
EXECUTE -> OBSERVE -> EVALUATE -> REPLAN -> VERIFY -> REQUEST_HUMAN_APPROVAL ->
COMPLETE / ESCALATED.

Every investigation persists its state in `investigations` and every agent
decision/tool call is persisted in `agent_decisions`.
"""
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.agents.investigation_agent import InvestigationAgent
from app.agents.notification_agent import NotificationFollowupAgent
from app.agents.report_understanding_agent import ReportUnderstandingAgent
from app.agents.verification_agent import OwnershipVerificationAgent
from app.config import settings
from app.models import FoundItem, Investigation, LostItem, User


class CentralOrchestrator:
    def __init__(self, db: Session):
        self.db = db
        self.analyst = ReportUnderstandingAgent(db)
        self.investigator = InvestigationAgent(db)
        self.verifier = OwnershipVerificationAgent(db)
        self.notifier = NotificationFollowupAgent(db)

    def _create_investigation(
        self,
        *,
        user_id: int,
        subject_type: str,
        subject_id: int,
        item_name: str,
    ) -> Investigation:
        goal = (
            f"Investigate {'lost' if subject_type == 'lost_item' else 'found'} report "
            f"'{item_name}' (#{subject_id}), discover credible opposite-pool matches, "
            "and manage safe verification."
        )
        inv = Investigation(
            user_id=user_id,
            subject_type=subject_type,
            subject_id=subject_id,
            goal=goal,
            current_stage="RECEIVE_GOAL",
            status="running",
            iteration_count=0,
            max_iterations=settings.max_investigation_iterations,
            tools_used=[],
            plan=[],
            findings={},
        )
        self.db.add(inv)
        self.db.flush()

        self.analyst.log_decision(
            investigation_id=inv.id,
            user_id=user_id,
            stage="RECEIVE_GOAL",
            subject_type=subject_type,
            subject_id=subject_id,
            decision="investigation_initialized",
            reasoning=goal,
        )
        return inv

    def handle_new_lost_report(self, user: User, fields: Dict[str, Any], image_path: Optional[str]) -> Dict[str, Any]:
        lost = LostItem(
            user_id=user.id,
            item_name=fields["item_name"],
            category=fields.get("category") or None,
            description=fields.get("description") or None,
            brand=fields.get("brand") or None,
            color=fields.get("color") or None,
            date_lost=fields.get("event_date"),
            time_lost=fields.get("event_time"),
            location_lost=fields.get("location") or None,
            private_details=fields.get("private_details") or None,
            image_path=image_path,
            status="investigating",
        )
        self.db.add(lost)
        self.db.flush()

        inv = self._create_investigation(
            user_id=user.id,
            subject_type="lost_item",
            subject_id=lost.id,
            item_name=lost.item_name,
        )

        # Stage: UNDERSTAND
        inv.current_stage = "UNDERSTAND"
        analysis = self.analyst.analyze(
            fields,
            image_path,
            subject_type="lost_item",
            investigation_id=inv.id,
            user_id=user.id,
            subject_id=lost.id,
        )
        lost.category = analysis["category"]
        lost.text_embedding = analysis["text_embedding"]
        lost.image_embedding = analysis["image_embedding"]
        lost.structured_attributes = analysis["structured_attributes"]
        lost.completeness_score = analysis["completeness"]
        lost.missing_fields = analysis["missing_fields"]
        lost.conflicts = analysis["conflicts"]
        lost.clarification_prompts = analysis["clarification_prompts"]
        self.db.commit()
        self.db.refresh(lost)

        if analysis["clarification_prompts"] and (analysis["conflicts"] or analysis["completeness"] < 0.45):
            self.notifier.notify_clarification_needed(
                user_id=user.id,
                item_name=lost.item_name,
                item_type="lost_item",
                item_id=lost.id,
                prompts=analysis["clarification_prompts"],
                investigation_id=inv.id,
            )

        return self.run_investigation_for_lost(lost, inv)

    def run_investigation_for_lost(self, lost: LostItem, inv: Optional[Investigation] = None) -> Dict[str, Any]:
        if inv is None:
            inv = self._create_investigation(
                user_id=lost.user_id,
                subject_type="lost_item",
                subject_id=lost.id,
                item_name=lost.item_name,
            )

        candidates = self.db.query(FoundItem).filter(FoundItem.status != "resolved").all()
        outcome = self.investigator.investigate(
            investigation=inv,
            new_item=lost,
            candidates_orm=candidates,
            direction="lost",
        )
        decisions = outcome["decisions"]
        if decisions:
            lost.status = "matched"
        else:
            lost.status = "open"
        self.db.commit()

        self._react_to_matches(decisions, inv)
        self.db.refresh(inv)
        self.db.refresh(lost)
        return {
            "item": lost,
            "investigation": inv,
            "matches_found": len(decisions),
        }

    def handle_new_found_report(self, user: User, fields: Dict[str, Any], image_path: Optional[str]) -> Dict[str, Any]:
        found = FoundItem(
            user_id=user.id,
            item_name=fields["item_name"],
            category=fields.get("category") or None,
            description=fields.get("description") or None,
            brand=fields.get("brand") or None,
            color=fields.get("color") or None,
            date_found=fields.get("event_date"),
            time_found=fields.get("event_time"),
            location_found=fields.get("location") or None,
            private_details=fields.get("private_details") or None,
            image_path=image_path,
            status="investigating",
        )
        self.db.add(found)
        self.db.flush()

        inv = self._create_investigation(
            user_id=user.id,
            subject_type="found_item",
            subject_id=found.id,
            item_name=found.item_name,
        )

        # Stage: UNDERSTAND
        inv.current_stage = "UNDERSTAND"
        analysis = self.analyst.analyze(
            fields,
            image_path,
            subject_type="found_item",
            investigation_id=inv.id,
            user_id=user.id,
            subject_id=found.id,
        )
        found.category = analysis["category"]
        found.text_embedding = analysis["text_embedding"]
        found.image_embedding = analysis["image_embedding"]
        found.structured_attributes = analysis["structured_attributes"]
        found.completeness_score = analysis["completeness"]
        found.missing_fields = analysis["missing_fields"]
        found.conflicts = analysis["conflicts"]
        found.clarification_prompts = analysis["clarification_prompts"]
        self.db.commit()
        self.db.refresh(found)

        if analysis["clarification_prompts"] and (analysis["conflicts"] or analysis["completeness"] < 0.45):
            self.notifier.notify_clarification_needed(
                user_id=user.id,
                item_name=found.item_name,
                item_type="found_item",
                item_id=found.id,
                prompts=analysis["clarification_prompts"],
                investigation_id=inv.id,
            )

        return self.run_investigation_for_found(found, inv)

    def run_investigation_for_found(self, found: FoundItem, inv: Optional[Investigation] = None) -> Dict[str, Any]:
        if inv is None:
            inv = self._create_investigation(
                user_id=found.user_id,
                subject_type="found_item",
                subject_id=found.id,
                item_name=found.item_name,
            )

        candidates = self.db.query(LostItem).filter(LostItem.status != "resolved").all()
        outcome = self.investigator.investigate(
            investigation=inv,
            new_item=found,
            candidates_orm=candidates,
            direction="found",
        )
        decisions = outcome["decisions"]
        if decisions:
            found.status = "matched"
        else:
            found.status = "open"
        self.db.commit()

        self._react_to_matches(decisions, inv)
        self.db.refresh(inv)
        self.db.refresh(found)
        return {
            "item": found,
            "investigation": inv,
            "matches_found": len(decisions),
        }

    def _react_to_matches(self, decisions: list, inv: Investigation) -> None:
        for d in decisions:
            match = d["match"]
            lost_item = self.db.query(LostItem).filter(LostItem.id == match.lost_item_id).first()
            found_item = self.db.query(FoundItem).filter(FoundItem.id == match.found_item_id).first()
            if not lost_item or not found_item:
                continue

            if d["tier"] == "auto_verify":
                try:
                    self.verifier.start(match, found_item, investigation_id=inv.id)
                except Exception as exc:
                    self.verifier.log_decision(
                        investigation_id=inv.id,
                        user_id=lost_item.user_id,
                        stage="VERIFY",
                        subject_type="match",
                        subject_id=match.id,
                        decision="verification_deferred_on_error",
                        reasoning=f"Verification setup encountered an error and deferred cleanly: {exc}",
                    )
                    self.db.commit()

            try:
                self.notifier.notify_match(
                    user_id=lost_item.user_id,
                    item_name=lost_item.item_name,
                    score=d["score"],
                    tier=d["tier"],
                    match_id=match.id,
                    investigation_id=inv.id,
                )
                if found_item.user_id != lost_item.user_id:
                    self.notifier.notify_match(
                        user_id=found_item.user_id,
                        item_name=found_item.item_name,
                        score=d["score"],
                        tier=d["tier"],
                        match_id=match.id,
                        investigation_id=inv.id,
                    )
            except Exception as exc:
                self.notifier.log_decision(
                    investigation_id=inv.id,
                    stage="NOTIFY",
                    subject_type="match",
                    subject_id=match.id,
                    decision="notification_error_recovered",
                    reasoning=f"Notification dispatch recovered from error: {exc}",
                )
                self.db.commit()

        if inv.status == "completed" and not inv.completed_at:
            inv.completed_at = datetime.now(timezone.utc)
            self.db.commit()


# Backwards-compatible alias
Orchestrator = CentralOrchestrator
