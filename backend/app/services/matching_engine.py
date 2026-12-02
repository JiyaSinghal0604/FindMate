"""
Backwards-compatible wrapper around FindMate's hybrid evidence comparison tool.
"""
from typing import Any, Dict

from app.services.investigation_tools import tool_evidence_comparison


def compute_match(lost: Dict[str, Any], found: Dict[str, Any]) -> Dict[str, Any]:
    lost_norm = {
        "id": lost.get("id", 0),
        "kind": "lost",
        "item_name": lost.get("item_name", ""),
        "category": lost.get("category"),
        "description": lost.get("description"),
        "brand": lost.get("brand"),
        "color": lost.get("color"),
        "event_date": lost.get("date") or lost.get("date_lost"),
        "location": lost.get("location") or lost.get("location_lost"),
        "text_embedding": lost.get("text_embedding"),
        "image_embedding": lost.get("image_embedding"),
    }
    found_norm = {
        "id": found.get("id", 1),
        "kind": "found",
        "item_name": found.get("item_name", ""),
        "category": found.get("category"),
        "description": found.get("description"),
        "brand": found.get("brand"),
        "color": found.get("color"),
        "event_date": found.get("date") or found.get("date_found"),
        "location": found.get("location") or found.get("location_found"),
        "text_embedding": found.get("text_embedding"),
        "image_embedding": found.get("image_embedding"),
    }
    res = tool_evidence_comparison(lost_norm, [found_norm], [found_norm["id"]])
    ev = res["evaluations"][found_norm["id"]]
    return {
        "score": ev["overall_score"],
        "reasons": ev["match_reasons"],
        "signal_scores": ev["signal_scores"],
        "supporting_evidence": ev["supporting_evidence"],
        "contradictory_evidence": ev["contradictory_evidence"],
        "missing_information": ev["missing_information"],
        "explanation": ev["explanation"],
    }
