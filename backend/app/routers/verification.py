from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.notification_agent import NotificationFollowupAgent
from app.agents.verification_agent import OwnershipVerificationAgent
from app.database import get_db
from app.models import Match, User, VerificationQuestion
from app.schemas import VerificationAnswer
from app.security import ensure_match_participant_or_admin, get_current_user

router = APIRouter(prefix="/matches", tags=["verification"])


@router.post("/{match_id}/verification/start")
def start_verification(
    match_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    lost_item, found_item = ensure_match_participant_or_admin(db, match, current_user)
    if current_user.role != "admin" and lost_item.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the claimant (lost item owner) or admin can initiate verification")

    agent = OwnershipVerificationAgent(db)
    questions = agent.start(match, found_item)
    return {"match_id": match.id, "status": match.status, "questions": questions}


@router.get("/{match_id}/verification/questions")
def list_verification_questions(
    match_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    ensure_match_participant_or_admin(db, match, current_user)

    questions = (
        db.query(VerificationQuestion)
        .filter(VerificationQuestion.match_id == match.id)
        .order_by(VerificationQuestion.id.asc())
        .all()
    )
    agent = OwnershipVerificationAgent(db)
    return {"match_id": match.id, "status": match.status, "questions": agent._serialize_questions(questions)}


@router.post("/{match_id}/verification/answer")
def answer_verification(
    match_id: int,
    payload: VerificationAnswer,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    lost_item, found_item = ensure_match_participant_or_admin(db, match, current_user)

    if current_user.role != "admin" and lost_item.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the claimant can submit verification answers")

    if match.status in ("connected", "rejected"):
        raise HTTPException(status_code=400, detail=f"Verification is already finalized ({match.status})")

    question = (
        db.query(VerificationQuestion)
        .filter(VerificationQuestion.id == payload.question_id, VerificationQuestion.match_id == match.id)
        .first()
    )
    if not question:
        raise HTTPException(status_code=404, detail="Verification question not found for this match")

    agent = OwnershipVerificationAgent(db)
    result = agent.submit_answer(match, question, payload.answer, user_id=current_user.id)

    if match.status in ("awaiting_admin_approval", "rejected", "escalated"):
        notifier = NotificationFollowupAgent(db)
        notifier.notify_verification_outcome(
            match=match,
            lost_item=lost_item,
            found_item=found_item,
            outcome=match.status,
        )

    return result


@router.get("/{match_id}/verification/status")
def verification_status(
    match_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    ensure_match_participant_or_admin(db, match, current_user)
    return {"match_id": match.id, "status": match.status, "admin_notes": match.admin_notes}
