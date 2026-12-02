"""
Backwards-compatible alias exposing InvestigationAgent as MatchingAgent.
"""
from app.agents.investigation_agent import InvestigationAgent as MatchingAgent

__all__ = ["MatchingAgent"]
