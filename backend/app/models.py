from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    Date,
    Time,
    Float,
    Boolean,
    ForeignKey,
    DateTime,
    JSON,
    func,
)
from sqlalchemy.orm import relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(150), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="user", index=True)  # "user" | "admin"
    student_id = Column(String(50))
    phone = Column(String(30))
    campus_zone = Column(String(120))
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    lost_items = relationship("LostItem", back_populates="user", cascade="all, delete-orphan")
    found_items = relationship("FoundItem", back_populates="user", cascade="all, delete-orphan")


class LostItem(Base):
    __tablename__ = "lost_items"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    item_name = Column(String(150), nullable=False)
    category = Column(String(50), index=True)
    description = Column(Text)
    brand = Column(String(100))
    color = Column(String(50))
    date_lost = Column(Date)
    time_lost = Column(Time)
    location_lost = Column(String(200))
    private_details = Column(Text)  # Protected owner-known details; hidden from other users
    image_path = Column(String(255))
    text_embedding = Column(JSON)
    image_embedding = Column(JSON)
    structured_attributes = Column(JSON)
    completeness_score = Column(Float, default=0.0)
    missing_fields = Column(JSON)
    conflicts = Column(JSON)
    clarification_prompts = Column(JSON)
    is_suspicious = Column(Boolean, default=False, nullable=False)
    suspicious_reason = Column(Text)
    status = Column(String(30), default="open", nullable=False, index=True)  # open, investigating, matched, resolved
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="lost_items")


class FoundItem(Base):
    __tablename__ = "found_items"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    item_name = Column(String(150), nullable=False)
    category = Column(String(50), index=True)
    description = Column(Text)
    brand = Column(String(100))
    color = Column(String(50))
    date_found = Column(Date)
    time_found = Column(Time)
    location_found = Column(String(200))
    private_details = Column(Text)  # Protected finder-supplied hidden details for ownership verification
    image_path = Column(String(255))
    text_embedding = Column(JSON)
    image_embedding = Column(JSON)
    structured_attributes = Column(JSON)
    completeness_score = Column(Float, default=0.0)
    missing_fields = Column(JSON)
    conflicts = Column(JSON)
    clarification_prompts = Column(JSON)
    is_suspicious = Column(Boolean, default=False, nullable=False)
    suspicious_reason = Column(Text)
    status = Column(String(30), default="open", nullable=False, index=True)  # open, investigating, matched, resolved
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="found_items")


class Investigation(Base):
    """
    Persistent investigation state for the Central Orchestrator.
    Survives server restarts and page refreshes.
    """
    __tablename__ = "investigations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_type = Column(String(30), nullable=False, index=True)  # "lost_item" | "found_item"
    subject_id = Column(Integer, nullable=False, index=True)
    goal = Column(Text, nullable=False)
    current_stage = Column(String(40), nullable=False, default="RECEIVE_GOAL")
    status = Column(String(40), nullable=False, default="running", index=True)
    iteration_count = Column(Integer, nullable=False, default=0)
    max_iterations = Column(Integer, nullable=False, default=8)
    tools_used = Column(JSON, default=list)
    plan = Column(JSON, default=list)
    findings = Column(JSON, default=dict)
    termination_reason = Column(Text)
    started_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    completed_at = Column(DateTime)


class Match(Base):
    __tablename__ = "matches"

    id = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    lost_item_id = Column(Integer, ForeignKey("lost_items.id", ondelete="CASCADE"), nullable=False, index=True)
    found_item_id = Column(Integer, ForeignKey("found_items.id", ondelete="CASCADE"), nullable=False, index=True)
    confidence_score = Column(Float, nullable=False)  # Hybrid similarity/compatibility index in [0,1] (not calibrated probability)
    signal_scores = Column(JSON)
    supporting_evidence = Column(JSON)
    contradictory_evidence = Column(JSON)
    missing_information = Column(JSON)
    match_reasons = Column(JSON)
    explanation = Column(Text)
    status = Column(String(40), default="pending", nullable=False, index=True)
    # statuses: pending, verifying, awaiting_admin_approval, verified, rejected, escalated, connected
    admin_notes = Column(Text)
    reviewed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())


class VerificationQuestion(Base):
    __tablename__ = "verification_questions"

    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    question = Column(Text, nullable=False)
    ground_truth_hint = Column(Text)
    detail_source = Column(String(40), default="private_details")
    created_at = Column(DateTime, server_default=func.now())


class VerificationAttempt(Base):
    __tablename__ = "verification_attempts"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(Integer, ForeignKey("verification_questions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    submitted_answer = Column(Text, nullable=False)
    is_correct = Column(Boolean)
    ai_confidence = Column(Float)
    grading_method = Column(String(40), default="hybrid")
    explanation = Column(Text)
    attempted_at = Column(DateTime, server_default=func.now())


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    match_id = Column(Integer, ForeignKey("matches.id", ondelete="SET NULL"), nullable=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True)
    event_key = Column(String(160), index=True)  # Dedup key per user
    title = Column(String(160), nullable=False, default="FindMate Update")
    message = Column(Text, nullable=False)
    priority = Column(String(20), nullable=False, default="normal")  # normal | high | urgent
    category = Column(String(30), nullable=False, default="match")
    link = Column(String(255))
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class ChatLog(Base):
    __tablename__ = "chat_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class AgentDecision(Base):
    """
    Persistent step-by-step autonomous agent execution & decision log.
    Backs the Agent Activity Monitor across refreshes and restarts.
    """
    __tablename__ = "agent_decisions"

    id = Column(Integer, primary_key=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="CASCADE"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_name = Column(String(60), nullable=False, index=True)
    stage = Column(String(40), nullable=False, default="DECIDE")
    subject_type = Column(String(50), index=True)
    subject_id = Column(Integer, index=True)
    selected_tool = Column(String(80))
    reason_for_selection = Column(Text)
    tool_input = Column(JSON)
    tool_output = Column(JSON)
    observation = Column(Text)
    decision = Column(String(120), nullable=False)
    reasoning = Column(Text)
    replan_note = Column(Text)
    confidence = Column(Float)
    duration_ms = Column(Integer)
    extra = Column(JSON)
    created_at = Column(DateTime, server_default=func.now(), index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_email = Column(String(150))
    action = Column(String(100), nullable=False, index=True)
    target_type = Column(String(50))
    target_id = Column(Integer)
    details = Column(JSON)
    created_at = Column(DateTime, server_default=func.now(), index=True)
