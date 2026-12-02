"""
FindMate Investigation Tool Registry & Hybrid Matching Engine.

All actual text/image/attribute similarity calculations are performed here by
deterministic Python functions (Sentence Transformers, CLIP, NumPy, Pandas,
RapidFuzz). The autonomous InvestigationAgent selects which tools to invoke
dynamically based on investigation state and intermediate observations.

Note: `overall_score` is a weighted hybrid similarity/compatibility index in
[0, 1] — it is NOT presented as a calibrated probability.
"""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import date
import time as pytime
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from rapidfuzz import fuzz

from app.config import settings
from app.services.embeddings import build_item_text, cosine_sim, embed_text_clip

SIGNAL_WEIGHTS = {
    "text": 0.34,
    "image": 0.18,
    "category": 0.14,
    "color": 0.09,
    "brand": 0.09,
    "location": 0.08,
    "time": 0.08,
}

COLOR_ALIASES = {
    "black": {"black", "dark", "jet black", "matte black", "charcoal", "obsidian"},
    "white": {"white", "cream", "ivory", "off-white", "pearl"},
    "blue": {"blue", "navy", "sky blue", "teal", "cobalt", "azure", "royal blue"},
    "red": {"red", "maroon", "crimson", "burgundy", "scarlet"},
    "green": {"green", "olive", "emerald", "forest green", "mint", "sage"},
    "grey": {"grey", "gray", "silver", "slate", "graphite", "space gray", "space grey"},
    "brown": {"brown", "tan", "beige", "khaki", "camel", "leather"},
    "yellow": {"yellow", "gold", "amber", "mustard"},
    "pink": {"pink", "rose", "rose gold", "magenta"},
    "purple": {"purple", "violet", "lavender"},
    "orange": {"orange", "coral", "rust"},
}

RELATED_CATEGORIES = {
    "id card": {"wallet", "cardholder", "accessories", "documents"},
    "wallet": {"id card", "bag", "accessories", "purse"},
    "calculator": {"electronics", "stationery"},
    "earbuds": {"electronics", "headphones", "audio"},
    "laptop": {"electronics", "tablet", "charger"},
    "phone": {"electronics", "tablet"},
    "water bottle": {"bottle", "flask", "accessories"},
    "keys": {"keychain", "accessories", "wallet"},
    "bag": {"backpack", "wallet", "accessories"},
    "backpack": {"bag", "accessories"},
    "watch": {"electronics", "accessories"},
    "glasses": {"accessories"},
}

LOCATION_SYNONYMS = {
    "central library": {"library", "main library", "central lib", "lib"},
    "student union": {"union", "student center", "student centre", "cafeteria"},
    "science building": {"science hall", "science block", "stem building", "lab building"},
    "engineering block": {"eng building", "engineering hall", "cs building", "computer lab"},
    "gym": {"sports complex", "recreation center", "rec center", "fitness center"},
}


def normalize_item_dict(item: Any, kind: str) -> Dict[str, Any]:
    """Normalize either a LostItem or FoundItem ORM instance into a uniform dict."""
    if isinstance(item, dict):
        return item
    is_lost = kind == "lost" or hasattr(item, "date_lost")
    return {
        "id": item.id,
        "kind": "lost" if is_lost else "found",
        "user_id": item.user_id,
        "item_name": item.item_name,
        "category": item.category,
        "description": item.description,
        "brand": item.brand,
        "color": item.color,
        "event_date": item.date_lost if is_lost else item.date_found,
        "event_time": item.time_lost if is_lost else item.time_found,
        "location": item.location_lost if is_lost else item.location_found,
        "image_path": item.image_path,
        "text_embedding": item.text_embedding,
        "image_embedding": item.image_embedding,
        "completeness_score": getattr(item, "completeness_score", None),
        "status": item.status,
    }


def _color_score(c1: Optional[str], c2: Optional[str]) -> Tuple[Optional[float], Optional[str]]:
    if not c1 or not c2:
        return None, None
    n1, n2 = c1.lower().strip(), c2.lower().strip()
    if n1 == n2:
        return 1.0, "exact"
    for group in COLOR_ALIASES.values():
        if n1 in group and n2 in group:
            return 0.85, "synonym"
    if n1 in n2 or n2 in n1:
        return 0.8, "partial"
    return 0.0, "mismatch"


def _brand_score(b1: Optional[str], b2: Optional[str]) -> Tuple[Optional[float], Optional[str]]:
    if not b1 or not b2:
        return None, None
    n1, n2 = b1.lower().strip(), b2.lower().strip()
    if n1 == n2:
        return 1.0, "exact"
    ratio = fuzz.token_sort_ratio(n1, n2) / 100.0
    if ratio >= 0.82:
        return round(ratio, 4), "fuzzy_match"
    return round(ratio, 4), "mismatch"


def _category_score(cat1: Optional[str], cat2: Optional[str]) -> Tuple[Optional[float], Optional[str]]:
    if not cat1 or not cat2:
        return None, None
    n1, n2 = cat1.lower().strip(), cat2.lower().strip()
    if n1 == n2:
        return 1.0, "exact"
    if n2 in RELATED_CATEGORIES.get(n1, set()) or n1 in RELATED_CATEGORIES.get(n2, set()):
        return 0.55, "related"
    if n1 == "other" or n2 == "other":
        return 0.35, "generic"
    return 0.0, "mismatch"


def _canonical_location(loc: str) -> str:
    low = loc.lower().strip()
    for canon, aliases in LOCATION_SYNONYMS.items():
        if canon in low or any(a in low for a in aliases):
            return canon
    return low


def _location_score(loc1: Optional[str], loc2: Optional[str]) -> Tuple[Optional[float], Optional[str]]:
    if not loc1 or not loc2:
        return None, None
    n1, n2 = loc1.lower().strip(), loc2.lower().strip()
    if n1 == n2:
        return 1.0, "exact"
    c1, c2 = _canonical_location(n1), _canonical_location(n2)
    if c1 == c2:
        return 0.9, "same_zone"
    ratio = fuzz.token_set_ratio(n1, n2) / 100.0
    if ratio >= 0.78:
        return round(ratio, 4), "nearby"
    return round(ratio, 4), "different"


def _time_score(
    d1: Optional[date], d2: Optional[date], target_kind: str = "lost"
) -> Tuple[Optional[float], Optional[str]]:
    if not d1 or not d2:
        return None, None
    lost_d = d1 if target_kind == "lost" else d2
    found_d = d2 if target_kind == "lost" else d1
    signed_gap = (found_d - lost_d).days
    delta_days = abs(signed_gap)

    # Causal plausibility check: an item found >2 days BEFORE it was reported lost is suspect
    if signed_gap < -2:
        return 0.1, "chronological_conflict"
    if delta_days == 0:
        return 1.0, "same_day"
    if delta_days <= 2:
        return 0.85, "within_48h"
    if delta_days <= 7:
        return round(max(0.4, 1.0 - (delta_days / 14.0)), 4), "close"
    if delta_days <= 21:
        return round(max(0.15, 1.0 - (delta_days / 21.0)), 4), "moderate_gap"
    return 0.05, "far"


# ---------------------------------------------------------------------------
# Tool 1: semantic_text_search
# ---------------------------------------------------------------------------
def tool_semantic_text_search(
    target: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    candidate_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    pool = [c for c in candidates if candidate_ids is None or c["id"] in candidate_ids]
    scores: Dict[int, float] = {}
    for c in pool:
        sim = cosine_sim(target.get("text_embedding"), c.get("text_embedding"))
        scores[c["id"]] = round(sim if sim is not None else 0.0, 4)

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return {
        "tool": "semantic_text_search",
        "evaluated_count": len(pool),
        "scores": scores,
        "top_candidates": [{"id": cid, "text_score": sc} for cid, sc in ranked[:5]],
    }


# ---------------------------------------------------------------------------
# Tool 2: image_similarity
# ---------------------------------------------------------------------------
def tool_image_similarity(
    target: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    candidate_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    pool = [c for c in candidates if candidate_ids is None or c["id"] in candidate_ids]
    target_img = target.get("image_embedding")
    scores: Dict[int, Optional[float]] = {}
    statuses: Dict[int, str] = {}

    if target_img is None:
        # Cross-modal fallback check only for diagnostics, while recording missing image on target
        target_clip_txt = embed_text_clip(build_item_text(target))
        for c in pool:
            if c.get("image_embedding") is not None and target_clip_txt is not None:
                xm = cosine_sim(target_clip_txt, c.get("image_embedding"))
                scores[c["id"]] = round(min(1.0, (xm or 0.0) * 1.4), 4)
                statuses[c["id"]] = "cross_modal_text_to_image"
            else:
                scores[c["id"]] = None
                statuses[c["id"]] = "missing_both_images"
    else:
        for c in pool:
            cand_img = c.get("image_embedding")
            if cand_img is not None:
                sim = cosine_sim(target_img, cand_img)
                scores[c["id"]] = sim
                statuses[c["id"]] = "image_to_image"
            else:
                cand_clip_txt = embed_text_clip(build_item_text(c))
                if cand_clip_txt is not None:
                    xm = cosine_sim(target_img, cand_clip_txt)
                    scores[c["id"]] = round(min(1.0, (xm or 0.0) * 1.4), 4)
                    statuses[c["id"]] = "cross_modal_image_to_text"
                else:
                    scores[c["id"]] = None
                    statuses[c["id"]] = "missing_candidate_image"

    ranked = sorted(
        [(cid, sc) for cid, sc in scores.items() if sc is not None],
        key=lambda x: x[1],
        reverse=True,
    )
    return {
        "tool": "image_similarity",
        "target_has_image": target_img is not None,
        "evaluated_count": len(pool),
        "scores": scores,
        "statuses": statuses,
        "top_candidates": [{"id": cid, "image_score": sc, "mode": statuses[cid]} for cid, sc in ranked[:5]],
    }


# ---------------------------------------------------------------------------
# Tool 3: category_comparison
# ---------------------------------------------------------------------------
def tool_category_comparison(
    target: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    candidate_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    pool = [c for c in candidates if candidate_ids is None or c["id"] in candidate_ids]
    scores: Dict[int, Optional[float]] = {}
    statuses: Dict[int, str] = {}
    for c in pool:
        sc, st = _category_score(target.get("category"), c.get("category"))
        scores[c["id"]] = sc
        statuses[c["id"]] = st or "not_available"
    return {
        "tool": "category_comparison",
        "target_category": target.get("category"),
        "scores": scores,
        "statuses": statuses,
    }


# ---------------------------------------------------------------------------
# Tool 4: color_brand_comparison
# ---------------------------------------------------------------------------
def tool_color_brand_comparison(
    target: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    candidate_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    pool = [c for c in candidates if candidate_ids is None or c["id"] in candidate_ids]
    color_scores: Dict[int, Optional[float]] = {}
    brand_scores: Dict[int, Optional[float]] = {}
    color_statuses: Dict[int, str] = {}
    brand_statuses: Dict[int, str] = {}
    for c in pool:
        cs, cst = _color_score(target.get("color"), c.get("color"))
        bs, bst = _brand_score(target.get("brand"), c.get("brand"))
        color_scores[c["id"]] = cs
        brand_scores[c["id"]] = bs
        color_statuses[c["id"]] = cst or "not_available"
        brand_statuses[c["id"]] = bst or "not_available"
    return {
        "tool": "color_brand_comparison",
        "color_scores": color_scores,
        "brand_scores": brand_scores,
        "color_statuses": color_statuses,
        "brand_statuses": brand_statuses,
    }


# ---------------------------------------------------------------------------
# Tool 5: location_proximity
# ---------------------------------------------------------------------------
def tool_location_proximity(
    target: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    candidate_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    pool = [c for c in candidates if candidate_ids is None or c["id"] in candidate_ids]
    scores: Dict[int, Optional[float]] = {}
    statuses: Dict[int, str] = {}
    for c in pool:
        sc, st = _location_score(target.get("location"), c.get("location"))
        scores[c["id"]] = sc
        statuses[c["id"]] = st or "not_available"
    return {
        "tool": "location_proximity",
        "target_location": target.get("location"),
        "scores": scores,
        "statuses": statuses,
    }


# ---------------------------------------------------------------------------
# Tool 6: time_proximity
# ---------------------------------------------------------------------------
def tool_time_proximity(
    target: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    candidate_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    pool = [c for c in candidates if candidate_ids is None or c["id"] in candidate_ids]
    scores: Dict[int, Optional[float]] = {}
    statuses: Dict[int, str] = {}
    for c in pool:
        sc, st = _time_score(target.get("event_date"), c.get("event_date"), target_kind=target.get("kind", "lost"))
        scores[c["id"]] = sc
        statuses[c["id"]] = st or "not_available"
    return {
        "tool": "time_proximity",
        "target_date": str(target.get("event_date")) if target.get("event_date") else None,
        "scores": scores,
        "statuses": statuses,
    }


# ---------------------------------------------------------------------------
# Tool 7: candidate_ranking (uses Pandas + NumPy re-normalized weighted aggregation)
# ---------------------------------------------------------------------------
def tool_candidate_ranking(
    target: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    collected_signals: Dict[str, Dict[str, Any]],
    candidate_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    pool = [c for c in candidates if candidate_ids is None or c["id"] in candidate_ids]
    if not pool:
        return {"tool": "candidate_ranking", "ranked": [], "ambiguous_cluster": False}

    rows = []
    text_map = collected_signals.get("semantic_text_search", {}).get("scores", {})
    img_map = collected_signals.get("image_similarity", {}).get("scores", {})
    img_modes = collected_signals.get("image_similarity", {}).get("statuses", {})
    cat_map = collected_signals.get("category_comparison", {}).get("scores", {})
    cb_data = collected_signals.get("color_brand_comparison", {})
    col_map = cb_data.get("color_scores", {})
    brd_map = cb_data.get("brand_scores", {})
    loc_map = collected_signals.get("location_proximity", {}).get("scores", {})
    tim_map = collected_signals.get("time_proximity", {}).get("scores", {})

    for c in pool:
        cid = c["id"]
        sig_vals = {
            "text": text_map.get(cid),
            "image": img_map.get(cid) if img_modes.get(cid) == "image_to_image" else None,
            "category": cat_map.get(cid),
            "color": col_map.get(cid),
            "brand": brd_map.get(cid),
            "location": loc_map.get(cid),
            "time": tim_map.get(cid),
        }
        # Include cross-modal CLIP as light visual signal if image-to-image wasn't available
        if sig_vals["image"] is None and img_map.get(cid) is not None:
            sig_vals["image"] = img_map.get(cid)

        avail_w = sum(SIGNAL_WEIGHTS[k] for k, v in sig_vals.items() if v is not None)
        if avail_w == 0:
            hybrid = 0.0
        else:
            hybrid = sum(
                (SIGNAL_WEIGHTS[k] / avail_w) * float(v)
                for k, v in sig_vals.items()
                if v is not None
            )
            # Apply modest bonus when cross-modal/image matches strongly, or penalty for direct contradiction
            if sig_vals.get("color") == 0.0:
                hybrid *= 0.88
            if sig_vals.get("category") == 0.0:
                hybrid *= 0.85

        rows.append(
            {
                "candidate_id": cid,
                "item_name": c.get("item_name"),
                "overall_score": round(float(max(0.0, min(1.0, hybrid))), 4),
                "signals_available": sum(1 for v in sig_vals.values() if v is not None),
                "text": sig_vals["text"],
                "image": sig_vals["image"],
                "category": sig_vals["category"],
                "color": sig_vals["color"],
                "brand": sig_vals["brand"],
                "location": sig_vals["location"],
                "time": sig_vals["time"],
            }
        )

    df = pd.DataFrame(rows).sort_values(by=["overall_score", "signals_available"], ascending=[False, False])
    ranked = df.to_dict(orient="records")

    viable = [r for r in ranked if r["overall_score"] >= settings.match_min_score]
    ambiguous = False
    gap = None
    if len(viable) >= 2:
        gap = round(float(viable[0]["overall_score"] - viable[1]["overall_score"]), 4)
        if gap < 0.10:
            ambiguous = True

    return {
        "tool": "candidate_ranking",
        "ranked": ranked[:10],
        "viable_count": len(viable),
        "ambiguous_cluster": ambiguous,
        "top_score_gap": gap,
    }


# ---------------------------------------------------------------------------
# Tool 8: evidence_comparison
# ---------------------------------------------------------------------------
def tool_evidence_comparison(
    target: Dict[str, Any],
    candidates: List[Dict[str, Any]],
    candidate_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    pool = [c for c in candidates if candidate_ids is None or c["id"] in candidate_ids]
    evaluations: Dict[int, Dict[str, Any]] = {}

    for c in pool:
        lost_d = target if target.get("kind") == "lost" else c
        found_d = c if target.get("kind") == "lost" else target

        text_sim = cosine_sim(lost_d.get("text_embedding"), found_d.get("text_embedding"))
        img_sim = cosine_sim(lost_d.get("image_embedding"), found_d.get("image_embedding"))
        img_mode = "image_to_image" if img_sim is not None else "not_available"
        if img_sim is None:
            if lost_d.get("image_embedding") is not None:
                xm = cosine_sim(lost_d.get("image_embedding"), embed_text_clip(build_item_text(found_d)))
                if xm is not None:
                    img_sim = round(min(1.0, xm * 1.4), 4)
                    img_mode = "cross_modal"
            elif found_d.get("image_embedding") is not None:
                xm = cosine_sim(embed_text_clip(build_item_text(lost_d)), found_d.get("image_embedding"))
                if xm is not None:
                    img_sim = round(min(1.0, xm * 1.4), 4)
                    img_mode = "cross_modal"

        cat_sim, cat_st = _category_score(lost_d.get("category"), found_d.get("category"))
        col_sim, col_st = _color_score(lost_d.get("color"), found_d.get("color"))
        brd_sim, brd_st = _brand_score(lost_d.get("brand"), found_d.get("brand"))
        loc_sim, loc_st = _location_score(lost_d.get("location"), found_d.get("location"))
        tim_sim, tim_st = _time_score(lost_d.get("event_date"), found_d.get("event_date"), target_kind="lost")

        signals = {
            "text": text_sim,
            "image": img_sim,
            "category": cat_sim,
            "color": col_sim,
            "brand": brd_sim,
            "location": loc_sim,
            "time": tim_sim,
        }

        avail_w = sum(SIGNAL_WEIGHTS[k] for k, v in signals.items() if v is not None)
        if avail_w == 0:
            overall = 0.0
        else:
            overall = sum((SIGNAL_WEIGHTS[k] / avail_w) * float(v) for k, v in signals.items() if v is not None)
            if col_sim == 0.0:
                overall *= 0.88
            if cat_sim == 0.0:
                overall *= 0.85
        overall = round(max(0.0, min(1.0, overall)), 4)

        supporting: List[str] = []
        contradictory: List[str] = []
        missing: List[str] = []
        reasons: Dict[str, str] = {}

        # Text evidence
        if text_sim is not None:
            if text_sim >= 0.70:
                reasons["text"] = "high"
                supporting.append(f"Strong semantic description alignment (cosine index {text_sim:.2f}).")
            elif text_sim >= 0.48:
                reasons["text"] = "medium"
                supporting.append(f"Moderate description overlap (cosine index {text_sim:.2f}).")
            else:
                reasons["text"] = "low"
                contradictory.append(f"Low textual description similarity ({text_sim:.2f}).")
        else:
            reasons["text"] = "not_available"
            missing.append("Text embedding missing on one or both reports.")

        # Image evidence
        if img_sim is not None:
            if img_sim >= 0.72:
                reasons["image"] = "high"
                supporting.append(f"Visual appearance ({img_mode.replace('_', ' ')}) aligns closely ({img_sim:.2f}).")
            elif img_sim >= 0.52:
                reasons["image"] = "medium"
                supporting.append(f"Moderate visual similarity ({img_sim:.2f}, {img_mode.replace('_', ' ')}).")
            else:
                reasons["image"] = "low"
                contradictory.append(f"Visual comparison ({img_mode.replace('_', ' ')}) scored low ({img_sim:.2f}).")
        else:
            reasons["image"] = "not_available"
            missing.append("Photo unavailable for visual comparison on one or both reports.")

        # Category
        if cat_sim is not None:
            if cat_st == "exact":
                reasons["category"] = "match"
                supporting.append(f"Exact category match: '{lost_d.get('category')}'.")
            elif cat_st in ("related", "generic"):
                reasons["category"] = "related"
                supporting.append(f"Compatible category ({lost_d.get('category')} vs {found_d.get('category')}).")
            else:
                reasons["category"] = "different"
                contradictory.append(f"Category conflict: '{lost_d.get('category')}' vs '{found_d.get('category')}'.")
        else:
            reasons["category"] = "not_available"
            missing.append("Category missing on at least one report.")

        # Color
        if col_sim is not None:
            if col_st in ("exact", "synonym", "partial"):
                reasons["color"] = "match"
                supporting.append(f"Color compatibility ({lost_d.get('color')} ~ {found_d.get('color')}).")
            else:
                reasons["color"] = "different"
                contradictory.append(f"Color mismatch: '{lost_d.get('color')}' vs '{found_d.get('color')}'.")
        else:
            reasons["color"] = "not_available"
            missing.append("Color missing on at least one report.")

        # Brand
        if brd_sim is not None:
            if brd_sim >= 0.80:
                reasons["brand"] = "match"
                supporting.append(f"Brand match ({lost_d.get('brand')} ~ {found_d.get('brand')}).")
            else:
                reasons["brand"] = "different"
                contradictory.append(f"Brand mismatch: '{lost_d.get('brand')}' vs '{found_d.get('brand')}'.")
        else:
            reasons["brand"] = "not_available"
            missing.append("Brand not provided on at least one report.")

        # Location
        if loc_sim is not None:
            if loc_st in ("exact", "same_zone"):
                reasons["location"] = "same"
                supporting.append(f"Reported in same campus zone ('{lost_d.get('location')}' / '{found_d.get('location')}').")
            elif loc_st == "nearby":
                reasons["location"] = "nearby"
                supporting.append(f"Nearby location overlap ('{lost_d.get('location')}' vs '{found_d.get('location')}').")
            else:
                reasons["location"] = "different"
                contradictory.append(f"Different locations: '{lost_d.get('location')}' vs '{found_d.get('location')}'.")
        else:
            reasons["location"] = "not_available"
            missing.append("Location missing on at least one report.")

        # Time
        if tim_sim is not None:
            if tim_st == "chronological_conflict":
                reasons["time"] = "conflict"
                contradictory.append("Chronological anomaly: found date precedes lost date by more than 2 days.")
            elif tim_st in ("same_day", "within_48h"):
                reasons["time"] = "same_day" if tim_st == "same_day" else "close"
                supporting.append(f"Timeframe compatible ({tim_st.replace('_', ' ')}).")
            elif tim_st in ("close", "moderate_gap"):
                reasons["time"] = "close"
                supporting.append("Reasonable time window between lost and found dates.")
            else:
                reasons["time"] = "far"
                contradictory.append("Dates are more than 3 weeks apart.")
        else:
            reasons["time"] = "not_available"
            missing.append("Event date missing on at least one report.")

        explanation = (
            f"Hybrid compatibility index {overall:.2f} (not a calibrated probability). "
            f"{len(supporting)} supporting signal(s), {len(contradictory)} contradiction(s), "
            f"{len(missing)} missing attribute(s)."
        )

        evaluations[c["id"]] = {
            "candidate_id": c["id"],
            "overall_score": overall,
            "signal_scores": {
                **{k: (round(float(v), 4) if v is not None else None) for k, v in signals.items()},
                "image_mode": img_mode,
            },
            "supporting_evidence": supporting,
            "contradictory_evidence": contradictory,
            "missing_information": missing,
            "match_reasons": reasons,
            "explanation": explanation,
        }

    return {
        "tool": "evidence_comparison",
        "evaluated_count": len(evaluations),
        "evaluations": evaluations,
    }


TOOL_REGISTRY: Dict[str, Callable[..., Dict[str, Any]]] = {
    "semantic_text_search": tool_semantic_text_search,
    "image_similarity": tool_image_similarity,
    "category_comparison": tool_category_comparison,
    "color_brand_comparison": tool_color_brand_comparison,
    "location_proximity": tool_location_proximity,
    "time_proximity": tool_time_proximity,
    "candidate_ranking": tool_candidate_ranking,
    "evidence_comparison": tool_evidence_comparison,
}


class ToolExecutionError(RuntimeError):
    pass


class SafeToolRunner:
    """
    Executes registered Python investigation tools with:
    - Allowlist validation (never executes arbitrary code)
    - Duplicate-action prevention
    - Per-tool timeout
    - Retry limit
    """

    def __init__(self, timeout_seconds: float | None = None, max_retries: int | None = None):
        self.timeout_seconds = timeout_seconds or settings.tool_timeout_seconds
        self.max_retries = max_retries if max_retries is not None else settings.max_tool_retries
        self.executed_signatures: set[Tuple[str, Tuple[int, ...]]] = set()

    def signature(self, tool_name: str, candidate_ids: Optional[List[int]]) -> Tuple[str, Tuple[int, ...]]:
        sig_ids = tuple(sorted(candidate_ids)) if candidate_ids is not None else (-1,)
        return (tool_name, sig_ids)

    def has_executed(self, tool_name: str, candidate_ids: Optional[List[int]] = None) -> bool:
        return self.signature(tool_name, candidate_ids) in self.executed_signatures

    def run(
        self,
        tool_name: str,
        *,
        target: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        candidate_ids: Optional[List[int]] = None,
        collected_signals: Optional[Dict[str, Any]] = None,
        allow_repeat: bool = False,
    ) -> Tuple[Dict[str, Any], int]:
        if tool_name not in TOOL_REGISTRY:
            raise ToolExecutionError(f"Tool '{tool_name}' is not in the registered tool allowlist.")

        sig = self.signature(tool_name, candidate_ids)
        if not allow_repeat and sig in self.executed_signatures:
            raise ToolExecutionError(f"Duplicate tool execution prevented for {tool_name}.")

        fn = TOOL_REGISTRY[tool_name]
        kwargs: Dict[str, Any] = {"target": target, "candidates": candidates, "candidate_ids": candidate_ids}
        if tool_name == "candidate_ranking":
            kwargs["collected_signals"] = collected_signals or {}

        last_err: Optional[Exception] = None
        start = pytime.perf_counter()
        for attempt in range(self.max_retries + 1):
            try:
                with ThreadPoolExecutor(max_workers=1) as pool:
                    fut = pool.submit(fn, **kwargs)
                    output = fut.result(timeout=self.timeout_seconds)
                elapsed_ms = int((pytime.perf_counter() - start) * 1000)
                self.executed_signatures.add(sig)
                return output, elapsed_ms
            except FuturesTimeoutError as exc:
                last_err = ToolExecutionError(f"Tool '{tool_name}' timed out after {self.timeout_seconds}s")
                if attempt >= self.max_retries:
                    raise last_err from exc
            except Exception as exc:
                last_err = exc
                if attempt >= self.max_retries:
                    raise ToolExecutionError(f"Tool '{tool_name}' failed after {attempt + 1} attempts: {exc}") from exc
        raise ToolExecutionError(str(last_err))
