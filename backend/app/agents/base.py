"""
Base agent abstraction for FindMate.

Every specialized agent logs structured stage transitions, tool selections,
observations, decisions, and replanning notes into `agent_decisions` so the
Agent Activity Monitor reflects real persisted backend reasoning.
"""
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models import AgentDecision


class Agent:
    name = "Agent"

    def __init__(self, db: Session):
        self.db = db

    def log_decision(
        self,
        *,
        decision: str,
        reasoning: str,
        stage: str = "DECIDE",
        investigation_id: Optional[int] = None,
        user_id: Optional[int] = None,
        subject_type: Optional[str] = None,
        subject_id: Optional[int] = None,
        selected_tool: Optional[str] = None,
        reason_for_selection: Optional[str] = None,
        tool_input: Optional[Dict[str, Any]] = None,
        tool_output: Optional[Dict[str, Any]] = None,
        observation: Optional[str] = None,
        replan_note: Optional[str] = None,
        confidence: Optional[float] = None,
        duration_ms: Optional[int] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> AgentDecision:
        record = AgentDecision(
            investigation_id=investigation_id,
            user_id=user_id,
            agent_name=self.name,
            stage=stage,
            subject_type=subject_type,
            subject_id=subject_id,
            selected_tool=selected_tool,
            reason_for_selection=reason_for_selection,
            tool_input=tool_input,
            tool_output=tool_output,
            observation=observation,
            decision=decision,
            reasoning=reasoning,
            replan_note=replan_note,
            confidence=confidence,
            duration_ms=duration_ms,
            extra=extra or {},
        )
        self.db.add(record)
        self.db.flush()
        return record
