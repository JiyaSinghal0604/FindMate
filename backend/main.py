from contextlib import asynccontextmanager
import os
import threading

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import User
from app.routers import admin, agents, auth, chat, dashboard, items, matching, notifications, verification
from app.security import hash_password

os.makedirs("uploads", exist_ok=True)


def init_db_and_seed_admin() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        admin_email = settings.default_admin_email.lower().strip()
        existing = db.query(User).filter(User.email == admin_email).first()
        if not existing:
            db.add(
                User(
                    full_name="FindMate Administrator",
                    email=admin_email,
                    hashed_password=hash_password(settings.default_admin_password),
                    role="admin",
                    student_id="ADMIN-01",
                    campus_zone="Central Operations",
                    is_active=True,
                )
            )
            db.commit()
    finally:
        db.close()


def _warmup_models() -> None:
    try:
        from app.services.embeddings import _text_model

        _text_model()
    except Exception:
        pass


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db_and_seed_admin()
    threading.Thread(target=_warmup_models, daemon=True).start()
    yield


app = FastAPI(
    title="FindMate — Autonomous Lost & Found Investigation Agent",
    description="Multi-agent autonomous lost-and-found investigation, hybrid matching, verification, and handover platform.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

app.include_router(auth.router)
app.include_router(items.router)
app.include_router(matching.router)
app.include_router(verification.router)
app.include_router(notifications.router)
app.include_router(agents.router)
app.include_router(dashboard.router)
app.include_router(chat.router)
app.include_router(admin.router)


@app.get("/")
def root():
    return {
        "service": "FindMate",
        "tagline": "An AI agent that investigates lost belongings and helps reunite them with their owners.",
        "status": "running",
    }


@app.get("/health")
def health():
    return {"status": "ok", "service": "FindMate"}
