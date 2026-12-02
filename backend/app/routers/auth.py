from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, User
from app.schemas import Token, UserCreate, UserOut, UserProfileUpdate
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserOut)
def signup(payload: UserCreate, db: Session = Depends(get_db)):
    normalized_email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        full_name=payload.full_name.strip(),
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        role="user",  # Never allow role escalation via public signup
        student_id=payload.student_id,
        phone=payload.phone,
        campus_zone=payload.campus_zone,
    )
    db.add(user)
    db.flush()
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            action="user_registered",
            target_type="user",
            target_id=user.id,
            details={"role": "user"},
        )
    )
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    email = form_data.username.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    token = create_access_token({"sub": str(user.id), "role": user.role})
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            action="user_login",
            target_type="user",
            target_id=user.id,
            details={"role": user.role},
        )
    )
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.post("/admin-login", response_model=Token)
def admin_login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    email = form_data.username.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid administrator email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator privileges required")

    token = create_access_token({"sub": str(user.id), "role": user.role})
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            action="admin_login",
            target_type="user",
            target_id=user.id,
            details={"role": user.role},
        )
    )
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/profile", response_model=UserOut)
def update_profile(
    payload: UserProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.student_id is not None:
        current_user.student_id = payload.student_id.strip() or None
    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None
    if payload.campus_zone is not None:
        current_user.campus_zone = payload.campus_zone.strip() or None
    db.commit()
    db.refresh(current_user)
    return current_user
