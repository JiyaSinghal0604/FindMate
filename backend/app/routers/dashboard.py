from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import FoundItem, Investigation, LostItem, Match, Notification, User
from app.routers.items import serialize_item
from app.routers.matching import serialize_match
from app.security import get_current_user

router = APIRouter(tags=["dashboard"])


@router.get("/public/stats")
def public_stats(db: Session = Depends(get_db)):
    lost_count = db.query(LostItem).count()
    found_count = db.query(FoundItem).count()
    inv_count = db.query(Investigation).count()
    reunited_count = db.query(Match).filter(Match.status == "connected").count()
    return {
        "total_reports": lost_count + found_count,
        "lost_reports": lost_count,
        "found_reports": found_count,
        "investigations_run": inv_count,
        "reunited_items": reunited_count,
        "autonomous_agents": 4,
    }


@router.get("/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    lost_items = (
        db.query(LostItem)
        .filter(LostItem.user_id == current_user.id)
        .order_by(LostItem.created_at.desc())
        .all()
    )
    found_items = (
        db.query(FoundItem)
        .filter(FoundItem.user_id == current_user.id)
        .order_by(FoundItem.created_at.desc())
        .all()
    )
    matches = (
        db.query(Match)
        .join(LostItem, Match.lost_item_id == LostItem.id)
        .join(FoundItem, Match.found_item_id == FoundItem.id)
        .filter((LostItem.user_id == current_user.id) | (FoundItem.user_id == current_user.id))
        .order_by(Match.confidence_score.desc())
        .all()
    )
    investigations = (
        db.query(Investigation)
        .filter(Investigation.user_id == current_user.id)
        .order_by(Investigation.started_at.desc())
        .limit(10)
        .all()
    )
    unread_notifications = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read == False)  # noqa: E712
        .count()
    )
    clarifications_needed = sum(
        1 for i in [*lost_items, *found_items] if (i.conflicts or (i.completeness_score or 0) < 0.45)
    )

    return {
        "counts": {
            "lost": len(lost_items),
            "found": len(found_items),
            "matches": len(matches),
            "investigations": len(investigations),
            "unread_notifications": unread_notifications,
            "clarifications_needed": clarifications_needed,
        },
        "recent_lost": [serialize_item(db, i, "lost") for i in lost_items[:4]],
        "recent_found": [serialize_item(db, i, "found") for i in found_items[:4]],
        "top_matches": [serialize_match(db, m, current_user) for m in matches[:5]],
    }
