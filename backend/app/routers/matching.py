from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import FoundItem, LostItem, Match, User
from app.schemas import ContactCounterparty, MatchOut, PublicItemSummary
from app.security import ensure_match_participant_or_admin, get_current_user
from app.services.matching_engine import compute_match

router = APIRouter(prefix="/matches", tags=["matches"])


def serialize_match(db: Session, match: Match, viewer: User) -> MatchOut:
    lost_item = db.query(LostItem).filter(LostItem.id == match.lost_item_id).first()
    found_item = db.query(FoundItem).filter(FoundItem.id == match.found_item_id).first()

    lost_summary = (
        PublicItemSummary(
            id=lost_item.id,
            item_name=lost_item.item_name,
            category=lost_item.category,
            description=lost_item.description,
            brand=lost_item.brand,
            color=lost_item.color,
            event_date=lost_item.date_lost,
            location=lost_item.location_lost,
            image_path=lost_item.image_path,
            status=lost_item.status,
        )
        if lost_item
        else None
    )
    found_summary = (
        PublicItemSummary(
            id=found_item.id,
            item_name=found_item.item_name,
            category=found_item.category,
            description=found_item.description,
            brand=found_item.brand,
            color=found_item.color,
            event_date=found_item.date_found,
            location=found_item.location_found,
            image_path=found_item.image_path,
            status=found_item.status,
        )
        if found_item
        else None
    )

    counterparty = None
    if match.status == "connected" and lost_item and found_item:
        target_uid = found_item.user_id if viewer.id == lost_item.user_id else lost_item.user_id
        other_user = db.query(User).filter(User.id == target_uid).first()
        if other_user:
            counterparty = ContactCounterparty(
                full_name=other_user.full_name,
                email=other_user.email,
                phone=other_user.phone,
            )

    return MatchOut(
        id=match.id,
        investigation_id=match.investigation_id,
        lost_item_id=match.lost_item_id,
        found_item_id=match.found_item_id,
        confidence_score=float(match.confidence_score),
        signal_scores=match.signal_scores or {},
        supporting_evidence=match.supporting_evidence or [],
        contradictory_evidence=match.contradictory_evidence or [],
        missing_information=match.missing_information or [],
        match_reasons=match.match_reasons or {},
        explanation=match.explanation,
        status=match.status,
        admin_notes=match.admin_notes,
        created_at=match.created_at,
        lost_item=lost_summary,
        found_item=found_summary,
        counterparty_contact=counterparty,
        is_claimant=bool(lost_item and lost_item.user_id == viewer.id),
    )


@router.get("", response_model=List[MatchOut])
def get_my_matches(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    matches = (
        db.query(Match)
        .join(LostItem, Match.lost_item_id == LostItem.id)
        .join(FoundItem, Match.found_item_id == FoundItem.id)
        .filter((LostItem.user_id == current_user.id) | (FoundItem.user_id == current_user.id))
        .order_by(Match.confidence_score.desc())
        .all()
    )
    return [serialize_match(db, m, current_user) for m in matches]


@router.get("/{match_id}", response_model=MatchOut)
def get_match(match_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    ensure_match_participant_or_admin(db, match, current_user)
    return serialize_match(db, match, current_user)


@router.post("/{match_id}/recompute", response_model=MatchOut)
def recompute_match(match_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    lost_item, found_item = ensure_match_participant_or_admin(db, match, current_user)

    res = compute_match(
        lost={
            "id": lost_item.id,
            "item_name": lost_item.item_name,
            "category": lost_item.category,
            "description": lost_item.description,
            "brand": lost_item.brand,
            "color": lost_item.color,
            "date_lost": lost_item.date_lost,
            "location_lost": lost_item.location_lost,
            "text_embedding": lost_item.text_embedding,
            "image_embedding": lost_item.image_embedding,
        },
        found={
            "id": found_item.id,
            "item_name": found_item.item_name,
            "category": found_item.category,
            "description": found_item.description,
            "brand": found_item.brand,
            "color": found_item.color,
            "date_found": found_item.date_found,
            "location_found": found_item.location_found,
            "text_embedding": found_item.text_embedding,
            "image_embedding": found_item.image_embedding,
        },
    )
    match.confidence_score = res["score"]
    match.signal_scores = res["signal_scores"]
    match.supporting_evidence = res["supporting_evidence"]
    match.contradictory_evidence = res["contradictory_evidence"]
    match.missing_information = res["missing_information"]
    match.match_reasons = res["reasons"]
    match.explanation = res["explanation"]
    db.commit()
    db.refresh(match)
    return serialize_match(db, match, current_user)
