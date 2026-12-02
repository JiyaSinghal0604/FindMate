from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AgentDecision, Investigation, User
from app.schemas import AgentDecisionOut, InvestigationOut
from app.security import get_current_user

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("/activity", response_model=List[AgentDecisionOut])
def get_agent_activity(
    limit: int = Query(50, le=200),
    agent_name: Optional[str] = None,
    stage: Optional[str] = None,
    investigation_id: Optional[int] = None,
    scope: str = Query("mine"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Returns persisted autonomous agent activity logs.
    - Regular users always see only decisions tied to their own reports/investigations.
    - Administrators can pass `scope=all` to monitor platform-wide agent activity.
    """
    q = db.query(AgentDecision)
    if current_user.role != "admin" or scope != "all":
        q = q.filter(AgentDecision.user_id == current_user.id)

    if agent_name:
        q = q.filter(AgentDecision.agent_name == agent_name)
    if stage:
        q = q.filter(AgentDecision.stage == stage)
    if investigation_id is not None:
        q = q.filter(AgentDecision.investigation_id == investigation_id)

    return q.order_by(AgentDecision.created_at.desc(), AgentDecision.id.desc()).limit(limit).all()


@router.get("/investigations", response_model=List[InvestigationOut])
def list_investigations(
    scope: str = Query("mine"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Investigation)
    if current_user.role != "admin" or scope != "all":
        q = q.filter(Investigation.user_id == current_user.id)
    return q.order_by(Investigation.started_at.desc(), Investigation.id.desc()).all()


@router.get("/investigations/{investigation_id}")
def get_investigation_detail(
    investigation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    inv = db.query(Investigation).filter(Investigation.id == investigation_id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")
    if current_user.role != "admin" and inv.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this investigation")

    steps = (
        db.query(AgentDecision)
        .filter(AgentDecision.investigation_id == inv.id)
        .order_by(AgentDecision.id.asc())
        .all()
    )
    return {
        "investigation": InvestigationOut.model_validate(inv),
        "steps": [AgentDecisionOut.model_validate(s) for s in steps],
    }
