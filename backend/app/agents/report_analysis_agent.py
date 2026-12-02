"""
Keep backwards-compatible alias if any module imports ReportAnalysisAgent.
"""
from app.agents.report_understanding_agent import ReportUnderstandingAgent as ReportAnalysisAgent

__all__ = ["ReportAnalysisAgent"]
