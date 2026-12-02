from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agents.notification_agent import NotificationFollowupAgent
from app.database import get_db
from app.models import (
    AgentDecision,
    AuditLog,
    FoundItem,
    Investigation,
    LostItem,
    Match,
    User,
    VerificationAttempt,
    VerificationQuestion,
)
from app.routers.items import serialize_item
from app.routers.matching import serialize_match
from app.schemas import AdminAdditionalVerificationRequest, AdminFlagSuspicious, AdminHandoverDecision
from app.security import require_admin

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/overview")
def admin_overview(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return {
        "users": db.query(User).count(),
        "lost_reports": db.query(LostItem).count(),
        "found_reports": db.query(FoundItem).count(),
        "total_matches": db.query(Match).count(),
        "awaiting_admin_approval": db.query(Match).filter(Match.status == "awaiting_admin_approval").count(),
        "escalated_matches": db.query(Match).filter(Match.status == "escalated").count(),
        "connected_handovers": db.query(Match).filter(Match.status == "connected").count(),
        "suspicious_reports": (
            db.query(LostItem).filter(LostItem.is_suspicious == True).count()  # noqa: E712
            + db.query(FoundItem).filter(FoundItem.is_suspicious == True).count()  # noqa: E712
        ),
        "investigations_total": db.query(Investigation).count(),
        "agent_decisions_total": db.query(AgentDecision).count(),
    }


@router.get("/reports")
def admin_list_reports(
    report_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    suspicious_only: bool = Query(False),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    results = []
    if report_type in (None, "all", "lost"):
        q = db.query(LostItem)
        if status:
            q = q.filter(LostItem.status == status)
        if suspicious_only:
            q = q.filter(LostItem.is_suspicious == True)  # noqa: E712
        for item in q.order_by(LostItem.created_at.desc()).all():
            owner = db.query(User).filter(User.id == item.user_id).first()
            serialized = serialize_item(db, item, "lost").model_dump()
            serialized["reporter_name"] = owner.full_name if owner else "Unknown"
            serialized["reporter_email"] = owner.email if owner else ""
            results.append(serialized)

    if report_type in (None, "all", "found"):
        q = db.query(FoundItem)
        if status:
            q = q.filter(FoundItem.status == status)
        if suspicious_only:
            q = q.filter(FoundItem.is_suspicious == True)  # noqa: E712
        for item in q.order_by(FoundItem.created_at.desc()).all():
            owner = db.query(User).filter(User.id == item.user_id).first()
            serialized = serialize_item(db, item, "found").model_dump()
            serialized["reporter_name"] = owner.full_name if owner else "Unknown"
            serialized["reporter_email"] = owner.email if owner else ""
            results.append(serialized)

    results.sort(key=lambda r: r.get("created_at") or datetime.min, reverse=True)
    return results


@router.post("/reports/{report_type}/{item_id}/flag")
def admin_flag_report(
    report_type: str,
    item_id: int,
    payload: AdminFlagSuspicious,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if report_type not in ("lost", "found"):
        raise HTTPException(status_code=400, detail="report_type must be 'lost' or 'found'")
    model = LostItem if report_type == "lost" else FoundItem
    item = db.query(model).filter(model.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Report not found")

    item.is_suspicious = payload.is_suspicious
    item.suspicious_reason = payload.reason
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            actor_email=admin.email,
            action="admin_flag_suspicious" if payload.is_suspicious else "admin_clear_suspicious",
            target_type=f"{report_type}_item",
            target_id=item.id,
            details={"reason": payload.reason},
        )
    )
    db.commit()
    return {"ok": True, "is_suspicious": item.is_suspicious, "reason": item.suspicious_reason}


@router.get("/matches")
def admin_list_matches(
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    q = db.query(Match)
    if status:
        q = q.filter(Match.status == status)
    rows = q.order_by(Match.created_at.desc(), Match.confidence_score.desc()).all()
    return [serialize_match(db, m, admin) for m in rows]


@router.get("/investigations")
def admin_list_investigations(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    invs = db.query(Investigation).order_by(Investigation.started_at.desc()).all()
    out = []
    for inv in invs:
        owner = db.query(User).filter(User.id == inv.user_id).first()
        steps = (
            db.query(AgentDecision)
            .filter(AgentDecision.investigation_id == inv.id)
            .order_by(AgentDecision.id.asc())
            .all()
        )
        out.append(
            {
                "id": inv.id,
                "user_id": inv.user_id,
                "reporter_email": owner.email if owner else "",
                "subject_type": inv.subject_type,
                "subject_id": inv.subject_id,
                "goal": inv.goal,
                "current_stage": inv.current_stage,
                "status": inv.status,
                "iteration_count": inv.iteration_count,
                "max_iterations": inv.max_iterations,
                "tools_used": inv.tools_used or [],
                "findings": inv.findings or {},
                "termination_reason": inv.termination_reason,
                "started_at": inv.started_at,
                "steps_count": len(steps),
            }
        )
    return out


@router.get("/verifications")
def admin_list_verifications(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    matches = (
        db.query(Match)
        .filter(Match.status.in_(["verifying", "awaiting_admin_approval", "escalated", "rejected", "connected"]))
        .order_by(Match.created_at.desc())
        .all()
    )
    items = []
    for m in matches:
        questions = (
            db.query(VerificationQuestion)
            .filter(VerificationQuestion.match_id == m.id)
            .order_by(VerificationQuestion.id.asc())
            .all()
        )
        q_details = []
        for q in questions:
            attempts = (
                db.query(VerificationAttempt)
                .filter(VerificationAttempt.question_id == q.id)
                .order_by(VerificationAttempt.attempted_at.desc())
                .all()
            )
            q_details.append(
                {
                    "id": q.id,
                    "question": q.question,
                    "ground_truth_hint": q.ground_truth_hint,
                    "detail_source": q.detail_source,
                    "attempts": [
                        {
                            "id": a.id,
                            "submitted_answer": a.submitted_answer,
                            "is_correct": a.is_correct,
                            "ai_confidence": a.ai_confidence,
                            "grading_method": a.grading_method,
                            "explanation": a.explanation,
                            "attempted_at": a.attempted_at,
                        }
                        for a in attempts
                    ],
                }
            )
        lost_item = db.query(LostItem).filter(LostItem.id == m.lost_item_id).first()
        found_item = db.query(FoundItem).filter(FoundItem.id == m.found_item_id).first()
        items.append(
            {
                "match": serialize_match(db, m, admin),
                "lost_private_details": lost_item.private_details if lost_item else None,
                "found_private_details": found_item.private_details if found_item else None,
                "questions": q_details,
            }
        )
    return items


def _serialize_handover_claim(db: Session, m: Match, admin: User) -> dict:
    lost_item = db.query(LostItem).filter(LostItem.id == m.lost_item_id).first()
    found_item = db.query(FoundItem).filter(FoundItem.id == m.found_item_id).first()
    claimant = db.query(User).filter(User.id == lost_item.user_id).first() if lost_item else None
    finder = db.query(User).filter(User.id == found_item.user_id).first() if found_item else None
    reviewer = db.query(User).filter(User.id == m.reviewed_by).first() if m.reviewed_by else None

    questions = (
        db.query(VerificationQuestion)
        .filter(VerificationQuestion.match_id == m.id)
        .order_by(VerificationQuestion.id.asc())
        .all()
    )
    q_details = []
    for q in questions:
        attempts = (
            db.query(VerificationAttempt)
            .filter(VerificationAttempt.question_id == q.id)
            .order_by(VerificationAttempt.attempted_at.desc())
            .all()
        )
        q_details.append(
            {
                "id": q.id,
                "question": q.question,
                "ground_truth_hint": q.ground_truth_hint,
                "detail_source": q.detail_source,
                "attempts": [
                    {
                        "id": a.id,
                        "submitted_answer": a.submitted_answer,
                        "is_correct": a.is_correct,
                        "ai_confidence": a.ai_confidence,
                        "grading_method": a.grading_method,
                        "explanation": a.explanation,
                        "attempted_at": a.attempted_at,
                    }
                    for a in attempts
                ],
            }
        )

    return {
        "match": serialize_match(db, m, admin).model_dump(),
        "claimant": (
            {
                "id": claimant.id,
                "full_name": claimant.full_name,
                "email": claimant.email,
                "student_id": claimant.student_id,
                "phone": claimant.phone,
            }
            if claimant
            else None
        ),
        "finder": (
            {
                "id": finder.id,
                "full_name": finder.full_name,
                "email": finder.email,
                "student_id": finder.student_id,
                "phone": finder.phone,
            }
            if finder
            else None
        ),
        "lost_item_full": serialize_item(db, lost_item, "lost").model_dump() if lost_item else None,
        "found_item_full": serialize_item(db, found_item, "found").model_dump() if found_item else None,
        "questions": q_details,
        "reviewed_by_email": reviewer.email if reviewer else None,
        "reviewed_at": m.reviewed_at,
    }


@router.get("/handovers")
def admin_handovers_queue(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    pending_rows = (
        db.query(Match)
        .filter(Match.status.in_(["awaiting_admin_approval", "escalated"]))
        .order_by(Match.created_at.desc())
        .all()
    )
    history_rows = (
        db.query(Match)
        .filter(Match.status.in_(["connected", "rejected"]))
        .order_by(Match.reviewed_at.desc(), Match.created_at.desc())
        .all()
    )
    return {
        "pending": [_serialize_handover_claim(db, m, admin) for m in pending_rows],
        "history": [_serialize_handover_claim(db, m, admin) for m in history_rows],
    }


@router.post("/matches/{match_id}/approve")
def admin_approve_handover(
    match_id: int,
    payload: AdminHandoverDecision,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    lost_item = db.query(LostItem).filter(LostItem.id == match.lost_item_id).first()
    found_item = db.query(FoundItem).filter(FoundItem.id == match.found_item_id).first()
    if not lost_item or not found_item:
        raise HTTPException(status_code=404, detail="Related items not found")

    match.status = "connected"
    match.admin_notes = payload.notes or "Approved by administrator."
    match.reviewed_by = admin.id
    match.reviewed_at = datetime.now(timezone.utc)
    lost_item.status = "resolved"
    found_item.status = "resolved"

    if match.investigation_id:
        inv = db.query(Investigation).filter(Investigation.id == match.investigation_id).first()
        if inv:
            inv.current_stage = "COMPLETED"
            inv.status = "completed"
            inv.termination_reason = "Handover approved by administrator."
            inv.completed_at = datetime.now(timezone.utc)

    db.add(
        AgentDecision(
            investigation_id=match.investigation_id,
            user_id=lost_item.user_id,
            agent_name="CentralOrchestrator",
            stage="REQUEST_HUMAN_APPROVAL",
            subject_type="match",
            subject_id=match.id,
            decision="handover_approved_by_admin",
            reasoning=f"Administrator {admin.email} approved handover. {match.admin_notes}",
            confidence=1.0,
        )
    )
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            actor_email=admin.email,
            action="admin_approve_handover",
            target_type="match",
            target_id=match.id,
            details={"notes": match.admin_notes, "lost_item_id": lost_item.id, "found_item_id": found_item.id},
        )
    )
    db.commit()

    NotificationFollowupAgent(db).notify_verification_outcome(
        match=match,
        lost_item=lost_item,
        found_item=found_item,
        outcome="connected",
    )
    return serialize_match(db, match, admin)


@router.post("/matches/{match_id}/reject")
def admin_reject_handover(
    match_id: int,
    payload: AdminHandoverDecision,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    reason = (payload.notes or "").strip()
    if not reason:
        raise HTTPException(status_code=400, detail="A rejection reason is required.")

    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    lost_item = db.query(LostItem).filter(LostItem.id == match.lost_item_id).first()
    found_item = db.query(FoundItem).filter(FoundItem.id == match.found_item_id).first()

    match.status = "rejected"
    match.admin_notes = reason
    match.reviewed_by = admin.id
    match.reviewed_at = datetime.now(timezone.utc)

    db.add(
        AgentDecision(
            investigation_id=match.investigation_id,
            user_id=lost_item.user_id if lost_item else None,
            agent_name="CentralOrchestrator",
            stage="REQUEST_HUMAN_APPROVAL",
            subject_type="match",
            subject_id=match.id,
            decision="handover_rejected_by_admin",
            reasoning=f"Administrator {admin.email} rejected handover: {reason}",
            confidence=1.0,
        )
    )
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            actor_email=admin.email,
            action="admin_reject_handover",
            target_type="match",
            target_id=match.id,
            details={"reason": reason},
        )
    )
    db.commit()

    if lost_item and found_item:
        NotificationFollowupAgent(db).notify_verification_outcome(
            match=match,
            lost_item=lost_item,
            found_item=found_item,
            outcome="rejected",
        )
    return serialize_match(db, match, admin)


@router.post("/matches/{match_id}/request-verification")
def admin_request_additional_verification(
    match_id: int,
    payload: AdminAdditionalVerificationRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    if match.status == "connected":
        raise HTTPException(status_code=400, detail="Match handover is already approved.")

    lost_item = db.query(LostItem).filter(LostItem.id == match.lost_item_id).first()
    found_item = db.query(FoundItem).filter(FoundItem.id == match.found_item_id).first()

    vq = VerificationQuestion(
        match_id=match.id,
        question=payload.question.strip(),
        ground_truth_hint=payload.expected_answer.strip(),
        detail_source="admin_follow_up",
    )
    db.add(vq)
    match.status = "verifying"
    match.admin_notes = (payload.notes or f"Additional verification requested by {admin.email}").strip()
    match.reviewed_by = admin.id
    match.reviewed_at = datetime.now(timezone.utc)

    db.add(
        AgentDecision(
            investigation_id=match.investigation_id,
            user_id=lost_item.user_id if lost_item else None,
            agent_name="CentralOrchestrator",
            stage="VERIFY",
            subject_type="match",
            subject_id=match.id,
            decision="admin_requested_additional_verification",
            reasoning=f"Administrator {admin.email} added follow-up verification question.",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            actor_email=admin.email,
            action="admin_request_additional_verification",
            target_type="match",
            target_id=match.id,
            details={"question": payload.question.strip(), "notes": match.admin_notes},
        )
    )
    db.commit()

    if lost_item and found_item:
        NotificationFollowupAgent(db).notify_verification_outcome(
            match=match,
            lost_item=lost_item,
            found_item=found_item,
            outcome="verifying_more",
        )
    return _serialize_handover_claim(db, match, admin)


@router.post("/matches/{match_id}/escalate")
def admin_escalate_match(
    match_id: int,
    payload: AdminHandoverDecision,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    match.status = "escalated"
    match.admin_notes = payload.notes or "Escalated for further review."
    match.reviewed_by = admin.id
    match.reviewed_at = datetime.now(timezone.utc)
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            actor_email=admin.email,
            action="admin_escalate_match",
            target_type="match",
            target_id=match.id,
            details={"notes": match.admin_notes},
        )
    )
    db.commit()
    return serialize_match(db, match, admin)


@router.get("/audit-logs")
def admin_audit_logs(limit: int = Query(100, le=300), db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit).all()
