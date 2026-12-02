from datetime import date, time
import os
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from PIL import Image
from sqlalchemy.orm import Session

from app.agents.orchestrator import CentralOrchestrator
from app.database import get_db
from app.models import FoundItem, Investigation, LostItem, User
from app.schemas import ItemClarificationUpdate, ItemOut, ReportSubmissionResponse
from app.security import get_current_user

router = APIRouter(prefix="/items", tags=["items"])

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB


def _parse_date(val: Optional[str]) -> Optional[date]:
    if not val or not val.strip():
        return None
    try:
        return date.fromisoformat(val.strip())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid date format '{val}'. Expected YYYY-MM-DD.") from exc


def _parse_time(val: Optional[str]) -> Optional[time]:
    if not val or not val.strip():
        return None
    cleaned = val.strip()
    if len(cleaned) == 5:
        cleaned = f"{cleaned}:00"
    try:
        return time.fromisoformat(cleaned)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Invalid time format '{val}'. Expected HH:MM.") from exc


def _save_image(image: Optional[UploadFile]) -> Optional[str]:
    if image is None or not image.filename:
        return None
    ext = os.path.splitext(image.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported image type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    content = image.file.read(MAX_IMAGE_BYTES + 1)
    if len(content) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Image exceeds 8 MB size limit.")
    if not content:
        return None

    rel_path = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}{ext}")
    with open(rel_path, "wb") as f:
        f.write(content)

    try:
        with Image.open(rel_path) as img:
            img.verify()
    except Exception as exc:
        os.remove(rel_path)
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image.") from exc

    return rel_path.replace("\\", "/")


def serialize_item(db: Session, item, report_type: str) -> ItemOut:
    is_lost = report_type == "lost"
    subject_type = "lost_item" if is_lost else "found_item"
    inv = (
        db.query(Investigation)
        .filter(Investigation.subject_type == subject_type, Investigation.subject_id == item.id)
        .order_by(Investigation.id.desc())
        .first()
    )
    return ItemOut(
        id=item.id,
        user_id=item.user_id,
        report_type=report_type,
        item_name=item.item_name,
        category=item.category,
        description=item.description,
        brand=item.brand,
        color=item.color,
        event_date=item.date_lost if is_lost else item.date_found,
        event_time=item.time_lost if is_lost else item.time_found,
        location=item.location_lost if is_lost else item.location_found,
        private_details=item.private_details,
        image_path=item.image_path,
        structured_attributes=item.structured_attributes,
        completeness_score=item.completeness_score or 0.0,
        missing_fields=item.missing_fields or [],
        conflicts=item.conflicts or [],
        clarification_prompts=item.clarification_prompts or [],
        is_suspicious=bool(item.is_suspicious),
        suspicious_reason=item.suspicious_reason,
        status=item.status,
        investigation_id=inv.id if inv else None,
        investigation_status=inv.status if inv else None,
        investigation_stage=inv.current_stage if inv else None,
        created_at=item.created_at,
    )


@router.post("/lost", response_model=ReportSubmissionResponse)
def report_lost(
    item_name: str = Form(...),
    category: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    brand: Optional[str] = Form(None),
    color: Optional[str] = Form(None),
    date_lost: Optional[str] = Form(None),
    time_lost: Optional[str] = Form(None),
    location_lost: Optional[str] = Form(None),
    private_details: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    parsed_date = _parse_date(date_lost)
    parsed_time = _parse_time(time_lost)
    image_path = _save_image(image)

    orchestrator = CentralOrchestrator(db)
    result = orchestrator.handle_new_lost_report(
        current_user,
        fields={
            "item_name": item_name.strip(),
            "category": category.strip() if category else None,
            "description": description.strip() if description else None,
            "brand": brand.strip() if brand else None,
            "color": color.strip() if color else None,
            "event_date": parsed_date,
            "event_time": parsed_time,
            "location": location_lost.strip() if location_lost else None,
            "private_details": private_details.strip() if private_details else None,
        },
        image_path=image_path,
    )
    item = result["item"]
    inv = result["investigation"]
    return ReportSubmissionResponse(
        item=serialize_item(db, item, "lost"),
        investigation_id=inv.id,
        investigation_status=inv.status,
        investigation_stage=inv.current_stage,
        matches_found=result["matches_found"],
        clarification_prompts=item.clarification_prompts or [],
        conflicts=item.conflicts or [],
        completeness_score=item.completeness_score or 0.0,
    )


@router.post("/found", response_model=ReportSubmissionResponse)
def report_found(
    item_name: str = Form(...),
    category: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    brand: Optional[str] = Form(None),
    color: Optional[str] = Form(None),
    date_found: Optional[str] = Form(None),
    time_found: Optional[str] = Form(None),
    location_found: Optional[str] = Form(None),
    private_details: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    parsed_date = _parse_date(date_found)
    parsed_time = _parse_time(time_found)
    image_path = _save_image(image)

    orchestrator = CentralOrchestrator(db)
    result = orchestrator.handle_new_found_report(
        current_user,
        fields={
            "item_name": item_name.strip(),
            "category": category.strip() if category else None,
            "description": description.strip() if description else None,
            "brand": brand.strip() if brand else None,
            "color": color.strip() if color else None,
            "event_date": parsed_date,
            "event_time": parsed_time,
            "location": location_found.strip() if location_found else None,
            "private_details": private_details.strip() if private_details else None,
        },
        image_path=image_path,
    )
    item = result["item"]
    inv = result["investigation"]
    return ReportSubmissionResponse(
        item=serialize_item(db, item, "found"),
        investigation_id=inv.id,
        investigation_status=inv.status,
        investigation_stage=inv.current_stage,
        matches_found=result["matches_found"],
        clarification_prompts=item.clarification_prompts or [],
        conflicts=item.conflicts or [],
        completeness_score=item.completeness_score or 0.0,
    )


@router.get("/lost", response_model=List[ItemOut])
def list_my_lost_items(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    items = (
        db.query(LostItem)
        .filter(LostItem.user_id == current_user.id)
        .order_by(LostItem.created_at.desc())
        .all()
    )
    return [serialize_item(db, i, "lost") for i in items]


@router.get("/found", response_model=List[ItemOut])
def list_my_found_items(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    items = (
        db.query(FoundItem)
        .filter(FoundItem.user_id == current_user.id)
        .order_by(FoundItem.created_at.desc())
        .all()
    )
    return [serialize_item(db, i, "found") for i in items]


@router.get("/lost/{item_id}", response_model=ItemOut)
def get_lost_item(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    item = db.query(LostItem).filter(LostItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Lost report not found")
    if item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to access this private report")
    return serialize_item(db, item, "lost")


@router.get("/found/{item_id}", response_model=ItemOut)
def get_found_item(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    item = db.query(FoundItem).filter(FoundItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Found report not found")
    if item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to access this private report")
    return serialize_item(db, item, "found")


@router.patch("/lost/{item_id}/clarify", response_model=ReportSubmissionResponse)
def clarify_lost_item(
    item_id: int,
    payload: ItemClarificationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(LostItem).filter(LostItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Lost report not found")
    if item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to edit this report")

    if payload.description is not None:
        item.description = payload.description.strip()
    if payload.color is not None:
        item.color = payload.color.strip()
    if payload.brand is not None:
        item.brand = payload.brand.strip()
    if payload.location is not None:
        item.location_lost = payload.location.strip()
    if payload.private_details is not None:
        item.private_details = payload.private_details.strip()

    orchestrator = CentralOrchestrator(db)
    analysis = orchestrator.analyst.analyze(
        {
            "item_name": item.item_name,
            "category": item.category,
            "description": item.description,
            "brand": item.brand,
            "color": item.color,
            "event_date": item.date_lost,
            "location": item.location_lost,
            "private_details": item.private_details,
        },
        item.image_path,
        subject_type="lost_item",
        user_id=item.user_id,
        subject_id=item.id,
    )
    item.category = analysis["category"]
    item.text_embedding = analysis["text_embedding"]
    item.structured_attributes = analysis["structured_attributes"]
    item.completeness_score = analysis["completeness"]
    item.missing_fields = analysis["missing_fields"]
    item.conflicts = analysis["conflicts"]
    item.clarification_prompts = analysis["clarification_prompts"]
    db.commit()

    res = orchestrator.run_investigation_for_lost(item)
    inv = res["investigation"]
    return ReportSubmissionResponse(
        item=serialize_item(db, item, "lost"),
        investigation_id=inv.id,
        investigation_status=inv.status,
        investigation_stage=inv.current_stage,
        matches_found=res["matches_found"],
        clarification_prompts=item.clarification_prompts or [],
        conflicts=item.conflicts or [],
        completeness_score=item.completeness_score or 0.0,
    )


@router.patch("/found/{item_id}/clarify", response_model=ReportSubmissionResponse)
def clarify_found_item(
    item_id: int,
    payload: ItemClarificationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.query(FoundItem).filter(FoundItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Found report not found")
    if item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to edit this report")

    if payload.description is not None:
        item.description = payload.description.strip()
    if payload.color is not None:
        item.color = payload.color.strip()
    if payload.brand is not None:
        item.brand = payload.brand.strip()
    if payload.location is not None:
        item.location_found = payload.location.strip()
    if payload.private_details is not None:
        item.private_details = payload.private_details.strip()

    orchestrator = CentralOrchestrator(db)
    analysis = orchestrator.analyst.analyze(
        {
            "item_name": item.item_name,
            "category": item.category,
            "description": item.description,
            "brand": item.brand,
            "color": item.color,
            "event_date": item.date_found,
            "location": item.location_found,
            "private_details": item.private_details,
        },
        item.image_path,
        subject_type="found_item",
        user_id=item.user_id,
        subject_id=item.id,
    )
    item.category = analysis["category"]
    item.text_embedding = analysis["text_embedding"]
    item.structured_attributes = analysis["structured_attributes"]
    item.completeness_score = analysis["completeness"]
    item.missing_fields = analysis["missing_fields"]
    item.conflicts = analysis["conflicts"]
    item.clarification_prompts = analysis["clarification_prompts"]
    db.commit()

    res = orchestrator.run_investigation_for_found(item)
    inv = res["investigation"]
    return ReportSubmissionResponse(
        item=serialize_item(db, item, "found"),
        investigation_id=inv.id,
        investigation_status=inv.status,
        investigation_stage=inv.current_stage,
        matches_found=res["matches_found"],
        clarification_prompts=item.clarification_prompts or [],
        conflicts=item.conflicts or [],
        completeness_score=item.completeness_score or 0.0,
    )


@router.post("/{report_type}/{item_id}/reinvestigate", response_model=ReportSubmissionResponse)
def reinvestigate(
    report_type: str,
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if report_type not in ("lost", "found"):
        raise HTTPException(status_code=400, detail="report_type must be 'lost' or 'found'")
    orchestrator = CentralOrchestrator(db)
    if report_type == "lost":
        item = db.query(LostItem).filter(LostItem.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Lost report not found")
        if item.user_id != current_user.id and current_user.role != "admin":
            raise HTTPException(status_code=403, detail="Not authorized")
        res = orchestrator.run_investigation_for_lost(item)
    else:
        item = db.query(FoundItem).filter(FoundItem.id == item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Found report not found")
        if item.user_id != current_user.id and current_user.role != "admin":
            raise HTTPException(status_code=403, detail="Not authorized")
        res = orchestrator.run_investigation_for_found(item)

    inv = res["investigation"]
    return ReportSubmissionResponse(
        item=serialize_item(db, item, report_type),
        investigation_id=inv.id,
        investigation_status=inv.status,
        investigation_stage=inv.current_stage,
        matches_found=res["matches_found"],
        clarification_prompts=item.clarification_prompts or [],
        conflicts=item.conflicts or [],
        completeness_score=item.completeness_score or 0.0,
    )
