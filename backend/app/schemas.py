from datetime import date, time, datetime
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth & User ----------
class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    student_id: Optional[str] = None
    phone: Optional[str] = None
    campus_zone: Optional[str] = None


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    student_id: Optional[str] = None
    phone: Optional[str] = None
    campus_zone: Optional[str] = None


class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str
    student_id: Optional[str] = None
    phone: Optional[str] = None
    campus_zone: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Items ----------
class ItemClarificationUpdate(BaseModel):
    description: Optional[str] = None
    color: Optional[str] = None
    brand: Optional[str] = None
    location: Optional[str] = None
    private_details: Optional[str] = None


class ItemOut(BaseModel):
    id: int
    user_id: int
    report_type: str = "lost"
    item_name: str
    category: Optional[str] = None
    description: Optional[str] = None
    brand: Optional[str] = None
    color: Optional[str] = None
    event_date: Optional[date] = None
    event_time: Optional[time] = None
    location: Optional[str] = None
    private_details: Optional[str] = None
    image_path: Optional[str] = None
    structured_attributes: Optional[Dict[str, Any]] = None
    completeness_score: float = 0.0
    missing_fields: List[str] = []
    conflicts: List[str] = []
    clarification_prompts: List[str] = []
    is_suspicious: bool = False
    suspicious_reason: Optional[str] = None
    status: str
    investigation_id: Optional[int] = None
    investigation_status: Optional[str] = None
    investigation_stage: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ReportSubmissionResponse(BaseModel):
    item: ItemOut
    investigation_id: int
    investigation_status: str
    investigation_stage: str
    matches_found: int
    clarification_prompts: List[str] = []
    conflicts: List[str] = []
    completeness_score: float


# ---------- Investigations ----------
class InvestigationOut(BaseModel):
    id: int
    user_id: int
    subject_type: str
    subject_id: int
    goal: str
    current_stage: str
    status: str
    iteration_count: int
    max_iterations: int
    tools_used: List[str] = []
    plan: List[Dict[str, Any]] = []
    findings: Dict[str, Any] = {}
    termination_reason: Optional[str] = None
    started_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# ---------- Matching ----------
class PublicItemSummary(BaseModel):
    id: int
    item_name: str
    category: Optional[str] = None
    description: Optional[str] = None
    brand: Optional[str] = None
    color: Optional[str] = None
    event_date: Optional[date] = None
    location: Optional[str] = None
    image_path: Optional[str] = None
    status: str


class ContactCounterparty(BaseModel):
    full_name: str
    email: str
    phone: Optional[str] = None


class MatchOut(BaseModel):
    id: int
    investigation_id: Optional[int] = None
    lost_item_id: int
    found_item_id: int
    confidence_score: float
    signal_scores: Dict[str, Any] = {}
    supporting_evidence: List[str] = []
    contradictory_evidence: List[str] = []
    missing_information: List[str] = []
    match_reasons: Dict[str, Any] = {}
    explanation: Optional[str] = None
    status: str
    admin_notes: Optional[str] = None
    created_at: Optional[datetime] = None
    lost_item: Optional[PublicItemSummary] = None
    found_item: Optional[PublicItemSummary] = None
    counterparty_contact: Optional[ContactCounterparty] = None
    is_claimant: bool = False


# ---------- Verification ----------
class VerificationAnswer(BaseModel):
    question_id: int
    answer: str = Field(..., min_length=1, max_length=1000)


class VerificationQuestionOut(BaseModel):
    question_id: int
    question: str
    answered: bool = False
    latest_is_correct: Optional[bool] = None
    latest_explanation: Optional[str] = None


# ---------- Notifications ----------
class NotificationOut(BaseModel):
    id: int
    match_id: Optional[int] = None
    investigation_id: Optional[int] = None
    title: str
    message: str
    priority: str
    category: str
    link: Optional[str] = None
    is_read: bool
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# ---------- Agent Activity ----------
class AgentDecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    investigation_id: Optional[int] = None
    agent_name: str
    stage: str
    subject_type: Optional[str] = None
    subject_id: Optional[int] = None
    selected_tool: Optional[str] = None
    reason_for_selection: Optional[str] = None
    tool_input: Optional[Dict[str, Any]] = None
    tool_output: Optional[Dict[str, Any]] = None
    observation: Optional[str] = None
    decision: str
    reasoning: Optional[str] = None
    replan_note: Optional[str] = None
    confidence: Optional[float] = None
    duration_ms: Optional[int] = None
    extra: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None


# ---------- Admin ----------
class AdminHandoverDecision(BaseModel):
    notes: Optional[str] = None


class AdminAdditionalVerificationRequest(BaseModel):
    question: str = Field(..., min_length=5, max_length=500)
    expected_answer: str = Field(..., min_length=1, max_length=500)
    notes: Optional[str] = None


class AdminFlagSuspicious(BaseModel):
    is_suspicious: bool = True
    reason: Optional[str] = None


# ---------- Chat / Assistant ----------
class ChatQuery(BaseModel):
    message: str = Field(..., min_length=2, max_length=1000)


class ChatResponse(BaseModel):
    reply: str
    matches: List[Dict[str, Any]] = []
