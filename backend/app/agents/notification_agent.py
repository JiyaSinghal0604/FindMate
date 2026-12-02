"""
Agent 4: NotificationFollowupAgent

Manages user notifications and case follow-up:
- Sends tier-appropriate, non-duplicate notifications (`event_key` deduplication).
- Tracks pending verification / unresolved cases and issues reminders without duplicates.
- Updates investigation status when handover or follow-up completes.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.agents.base import Agent
from app.models import FoundItem, Investigation, LostItem, Match, Notification
from app.services.llm_client import generate_text, is_llm_configured

DRAFT_PROMPT = (
    "Write ONE short, clear notification (under 22 words) for a FindMate user "
    "about their lost-and-found investigation. Be concrete and accurate."
)


class NotificationFollowupAgent(Agent):
    name = "NotificationFollowupAgent"

    def _create_dedup_notification(
        self,
        *,
        user_id: int,
        event_key: str,
        title: str,
        message: str,
        priority: str = "normal",
        category: str = "match",
        link: Optional[str] = None,
        match_id: Optional[int] = None,
        investigation_id: Optional[int] = None,
        log_decision_name: Optional[str] = None,
        log_reasoning: Optional[str] = None,
        confidence: Optional[float] = None,
    ) -> Optional[Notification]:
        existing = (
            self.db.query(Notification)
            .filter(Notification.user_id == user_id, Notification.event_key == event_key)
            .first()
        )
        if existing:
            return existing

        note = Notification(
            user_id=user_id,
            match_id=match_id,
            investigation_id=investigation_id,
            event_key=event_key,
            title=title,
            message=message,
            priority=priority,
            category=category,
            link=link,
        )
        self.db.add(note)
        self.db.flush()

        if log_decision_name:
            self.log_decision(
                investigation_id=investigation_id,
                user_id=user_id,
                stage="NOTIFY",
                subject_type="notification",
                subject_id=note.id,
                decision=log_decision_name,
                reasoning=log_reasoning or message,
                confidence=confidence,
                extra={"event_key": event_key, "priority": priority, "category": category},
            )
        return note

    def notify_match(
        self,
        *,
        user_id: int,
        item_name: str,
        score: float,
        tier: str,
        match_id: int,
        investigation_id: Optional[int] = None,
    ) -> Notification:
        pct = round(score * 100)
        if tier == "auto_verify":
            priority = "high"
            title = "Strong Match — Verification Ready"
            fallback_msg = (
                f"FindMate found a strong candidate match ({pct}% hybrid index) for '{item_name}' "
                "and prepared ownership verification questions."
            )
        elif tier == "ambiguous_candidate":
            priority = "normal"
            title = "Multiple Possible Matches Found"
            fallback_msg = (
                f"FindMate found competing matches (top {pct}% index) for '{item_name}'. "
                "Please compare candidate details carefully."
            )
        else:
            priority = "normal"
            title = "Potential Match Discovered"
            fallback_msg = (
                f"A possible match ({pct}% hybrid index) for '{item_name}' is ready for review."
            )

        msg = fallback_msg
        if is_llm_configured():
            try:
                msg = generate_text(DRAFT_PROMPT, fallback_msg).strip() or fallback_msg
            except Exception:
                msg = fallback_msg

        note = self._create_dedup_notification(
            user_id=user_id,
            event_key=f"match:{match_id}:user:{user_id}:tier:{tier}",
            title=title,
            message=msg,
            priority=priority,
            category="match",
            link=f"/matches?matchId={match_id}",
            match_id=match_id,
            investigation_id=investigation_id,
            log_decision_name=f"notify_{priority}_priority",
            log_reasoning=f"Issued deduplicated {priority}-priority notification for tier '{tier}' (score={score:.2f}).",
            confidence=score,
        )
        self.db.commit()
        return note

    def notify_clarification_needed(
        self,
        *,
        user_id: int,
        item_name: str,
        item_type: str,
        item_id: int,
        prompts: list[str],
        investigation_id: Optional[int] = None,
    ) -> Optional[Notification]:
        if not prompts:
            return None
        note = self._create_dedup_notification(
            user_id=user_id,
            event_key=f"clarify:{item_type}:{item_id}",
            title="Additional Report Details Recommended",
            message=f"Your report for '{item_name}' needs clarification: {prompts[0]}",
            priority="normal",
            category="clarification",
            link="/my-lost" if item_type == "lost_item" else "/my-found",
            investigation_id=investigation_id,
            log_decision_name="notify_clarification_requested",
            log_reasoning="Notified reporter about missing details or detected report conflicts.",
        )
        self.db.commit()
        return note

    def notify_verification_outcome(
        self,
        *,
        match: Match,
        lost_item: LostItem,
        found_item: FoundItem,
        outcome: str,
    ) -> None:
        if outcome == "awaiting_admin_approval":
            self._create_dedup_notification(
                user_id=lost_item.user_id,
                event_key=f"verif_passed:{match.id}:user:{lost_item.user_id}",
                title="Verification Passed — Awaiting Admin Approval",
                message=f"You passed ownership checks for '{lost_item.item_name}'. An administrator is reviewing final handover.",
                priority="high",
                category="verification",
                link=f"/verification/{match.id}",
                match_id=match.id,
                investigation_id=match.investigation_id,
                log_decision_name="notify_awaiting_admin_approval",
                log_reasoning="Verification passed; notified claimant of pending admin handover approval.",
            )
            self._create_dedup_notification(
                user_id=found_item.user_id,
                event_key=f"verif_passed:{match.id}:user:{found_item.user_id}",
                title="Claimant Verified — Pending Admin Handover",
                message=f"A claimant passed ownership questions for '{found_item.item_name}'. Admin handover approval is pending.",
                priority="high",
                category="verification",
                link=f"/matches?matchId={match.id}",
                match_id=match.id,
                investigation_id=match.investigation_id,
            )
        elif outcome == "connected":
            self._create_dedup_notification(
                user_id=lost_item.user_id,
                event_key=f"connected:{match.id}:user:{lost_item.user_id}",
                title="Handover Approved — Contact Unlocked",
                message=f"Admin approved handover for '{lost_item.item_name}'. Finder contact details are now unlocked.",
                priority="urgent",
                category="handover",
                link=f"/matches?matchId={match.id}",
                match_id=match.id,
                investigation_id=match.investigation_id,
                log_decision_name="notify_handover_approved",
                log_reasoning="Admin approved handover; unlocked contact details for both parties.",
            )
            self._create_dedup_notification(
                user_id=found_item.user_id,
                event_key=f"connected:{match.id}:user:{found_item.user_id}",
                title="Handover Approved — Owner Connected",
                message=f"Admin approved handover for '{found_item.item_name}'. Owner contact details are now unlocked.",
                priority="urgent",
                category="handover",
                link=f"/matches?matchId={match.id}",
                match_id=match.id,
                investigation_id=match.investigation_id,
            )
        elif outcome == "verifying_more":
            self._create_dedup_notification(
                user_id=lost_item.user_id,
                event_key=f"verif_more:{match.id}:{len(match.admin_notes or '')}",
                title="Additional Verification Requested",
                message=f"An administrator requested additional verification for '{lost_item.item_name}'. Please answer the new question.",
                priority="high",
                category="verification",
                link=f"/verification/{match.id}",
                match_id=match.id,
                investigation_id=match.investigation_id,
                log_decision_name="notify_additional_verification",
                log_reasoning="Administrator requested an extra verification check from claimant.",
            )
        elif outcome in ("rejected", "escalated"):
            self._create_dedup_notification(
                user_id=lost_item.user_id,
                event_key=f"verif_{outcome}:{match.id}:user:{lost_item.user_id}",
                title=f"Verification {outcome.title()}",
                message=(
                    f"Ownership verification for '{lost_item.item_name}' was {outcome}. "
                    + ("An administrator will review this case." if outcome == "escalated" else "Claim did not match protected details.")
                ),
                priority="high",
                category="verification",
                link=f"/verification/{match.id}",
                match_id=match.id,
                investigation_id=match.investigation_id,
                log_decision_name=f"notify_verification_{outcome}",
                log_reasoning=f"Notified claimant that verification outcome is '{outcome}'.",
            )
        self.db.commit()

    def scan_unresolved_followups(self, user_id: Optional[int] = None) -> int:
        """
        Detect matches stuck in `verifying` or `pending` and send non-duplicate reminders.
        """
        q = self.db.query(Match).filter(Match.status.in_(["verifying", "pending"]))
        reminders_sent = 0
        cutoff = datetime.now(timezone.utc) - timedelta(hours=12)
        for m in q.all():
            lost_item = self.db.query(LostItem).filter(LostItem.id == m.lost_item_id).first()
            if not lost_item:
                continue
            if user_id is not None and lost_item.user_id != user_id:
                continue
            created = m.created_at
            if created and created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
            if created and created <= cutoff:
                existing = (
                    self.db.query(Notification)
                    .filter(
                        Notification.user_id == lost_item.user_id,
                        Notification.event_key == f"reminder:match:{m.id}",
                    )
                    .first()
                )
                if not existing:
                    self._create_dedup_notification(
                        user_id=lost_item.user_id,
                        event_key=f"reminder:match:{m.id}",
                        title="Pending Match Follow-up Reminder",
                        message=f"Your potential match for '{lost_item.item_name}' is still awaiting your review/verification.",
                        priority="normal",
                        category="reminder",
                        link=f"/verification/{m.id}",
                        match_id=m.id,
                        investigation_id=m.investigation_id,
                        log_decision_name="send_followup_reminder",
                        log_reasoning=f"Match #{m.id} remained unresolved; sent deduplicated follow-up reminder.",
                    )
                    reminders_sent += 1
        if reminders_sent:
            self.db.commit()
        return reminders_sent


# Backwards-compatible alias
NotificationAgent = NotificationFollowupAgent
