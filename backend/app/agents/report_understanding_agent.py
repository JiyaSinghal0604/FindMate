"""
Agent 1: ReportUnderstandingAgent

Transforms raw lost or found reports into structured item representations:
- Extracts structured item attributes and infers category if left blank.
- Identifies missing critical information (color, brand, location, photo, private details).
- Detects conflicting descriptions (category vs item name, color vs text, future date).
- Generates targeted clarification prompts when needed.
- Computes completeness score and generates text + image embeddings.
"""
from datetime import date
import re
from typing import Any, Dict, List, Optional

from app.agents.base import Agent
from app.services.embeddings import build_item_text, embed_image, embed_text
from app.services.llm_client import generate_json, is_llm_configured

CATEGORY_KEYWORDS = {
    "ID Card": ("id card", "student id", "license", "badge", "passport", "campus card"),
    "Wallet": ("wallet", "purse", "cardholder", "billfold"),
    "Calculator": ("calculator", "casio", "ti-84", "ti84", "fx-"),
    "Earbuds": ("earbud", "airpod", "airpods", "headphone", "buds", "galaxy buds"),
    "Water Bottle": ("bottle", "hydro flask", "hydroflask", "tumbler", "thermos", "stanley", "flask"),
    "Laptop": ("laptop", "macbook", "thinkpad", "notebook", "chromebook", "dell xps"),
    "Phone": ("phone", "iphone", "galaxy s", "pixel", "smartphone"),
    "Keys": ("key", "keys", "keychain", "car key", "fob"),
    "Backpack": ("backpack", "bag", "rucksack", "tote", "satchel"),
    "Glasses": ("glasses", "sunglasses", "spectacles", "eyeglass"),
    "Watch": ("watch", "apple watch", "smartwatch", "garmin"),
}

COMMON_COLORS = ("black", "white", "blue", "red", "green", "grey", "gray", "silver", "brown", "yellow", "gold", "pink", "purple", "orange")
COMMON_BRANDS = ("apple", "samsung", "hydro flask", "casio", "sony", "nike", "adidas", "fossil", "dell", "lenovo", "hp", "stanley", "jbl", "bose")

CATEGORY_PROMPT = """Infer the best category from: ID Card, Wallet, Calculator, Earbuds, Water Bottle, Laptop, Phone, Keys, Backpack, Glasses, Watch, Other.
Reply ONLY with JSON: {"category": "<category>"}"""


class ReportUnderstandingAgent(Agent):
    name = "ReportUnderstandingAgent"

    def _infer_category(self, fields: Dict[str, Any]) -> tuple[str, str]:
        blob = f"{fields.get('item_name', '')} {fields.get('description', '')}".lower()
        for cat, kws in CATEGORY_KEYWORDS.items():
            if any(kw in blob for kw in kws):
                return cat, "keyword_extraction"

        if is_llm_configured():
            try:
                res = generate_json(
                    CATEGORY_PROMPT,
                    f"Item: {fields.get('item_name', '')} — {fields.get('description', '')}",
                )
                inferred = res.get("category")
                if inferred:
                    return str(inferred), "llm_inference"
            except Exception:
                pass
        return "Other", "default_fallback"

    def _detect_conflicts(self, fields: Dict[str, Any], category: str) -> List[str]:
        conflicts: List[str] = []
        blob = f"{fields.get('item_name', '')} {fields.get('description', '')}".lower()

        # 1. Color conflict between explicit field and narrative text
        explicit_color = (fields.get("color") or "").strip().lower()
        if explicit_color:
            mentioned_colors = [c for c in COMMON_COLORS if re.search(rf"\b{c}\b", blob)]
            if mentioned_colors and explicit_color not in mentioned_colors:
                # Allow grey/gray equivalence
                if not ({explicit_color, *mentioned_colors} <= {"grey", "gray", "silver"}):
                    conflicts.append(
                        f"Color field says '{fields.get('color')}', but description/title mentions {mentioned_colors}."
                    )

        # 2. Brand conflict
        explicit_brand = (fields.get("brand") or "").strip().lower()
        if explicit_brand:
            mentioned_brands = [b for b in COMMON_BRANDS if b in blob]
            if mentioned_brands and explicit_brand not in mentioned_brands:
                conflicts.append(
                    f"Brand field says '{fields.get('brand')}', while text mentions {mentioned_brands}."
                )

        # 3. Category vs item name conflict
        inferred_from_name, _ = self._infer_category({"item_name": fields.get("item_name", ""), "description": ""})
        if category and inferred_from_name != "Other" and category.lower() != inferred_from_name.lower():
            conflicts.append(
                f"Selected category '{category}' conflicts with item title suggesting '{inferred_from_name}'."
            )

        # 4. Future date check
        ev_date = fields.get("event_date")
        if isinstance(ev_date, date) and ev_date > date.today():
            conflicts.append(f"Reported date ({ev_date}) is in the future.")

        return conflicts

    def _missing_and_clarifications(
        self,
        fields: Dict[str, Any],
        image_path: Optional[str],
        conflicts: List[str],
    ) -> tuple[List[str], List[str]]:
        missing: List[str] = []
        prompts: List[str] = []

        desc = (fields.get("description") or "").strip()
        if len(desc) < 15:
            missing.append("detailed_description")
            prompts.append("Add distinguishing traits (stickers, scratches, markings, or contents) to strengthen matching.")
        if not (fields.get("color") or "").strip():
            missing.append("color")
            prompts.append("Specify the primary color so color comparison can narrow candidates.")
        if not (fields.get("brand") or "").strip():
            missing.append("brand")
            prompts.append("Include the brand/manufacturer if visible.")
        if not (fields.get("location") or "").strip():
            missing.append("location")
            prompts.append("Add the campus building, floor, or zone where this occurred.")
        if not image_path:
            missing.append("photograph")
            prompts.append("No photo uploaded — investigation will rely on text, metadata, and context signals.")
        if not (fields.get("private_details") or "").strip():
            missing.append("private_details")
            prompts.append("Provide private identifying details to protect ownership verification.")

        for c in conflicts:
            prompts.append(f"Resolve potential contradiction: {c}")

        return missing, prompts

    def _completeness_score(self, fields: Dict[str, Any], image_path: Optional[str]) -> float:
        score = 0.0
        if fields.get("item_name") and len(fields["item_name"].strip()) >= 3:
            score += 0.15
        if fields.get("description") and len(fields["description"].strip()) >= 15:
            score += 0.25
        if fields.get("color"):
            score += 0.12
        if fields.get("brand"):
            score += 0.12
        if fields.get("location"):
            score += 0.12
        if fields.get("event_date"):
            score += 0.08
        if image_path:
            score += 0.08
        if fields.get("private_details") and len(fields["private_details"].strip()) >= 5:
            score += 0.08
        return round(min(1.0, score), 2)

    def analyze(
        self,
        fields: Dict[str, Any],
        image_path: Optional[str],
        subject_type: str,
        investigation_id: Optional[int] = None,
        user_id: Optional[int] = None,
        subject_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        category = (fields.get("category") or "").strip()
        inferred_method = None
        if not category and fields.get("item_name"):
            category, inferred_method = self._infer_category(fields)
            self.log_decision(
                investigation_id=investigation_id,
                user_id=user_id,
                stage="UNDERSTAND",
                subject_type=subject_type,
                subject_id=subject_id,
                decision="inferred_category",
                reasoning=f"Category omitted; inferred '{category}' via {inferred_method}.",
                confidence=0.78,
                extra={"inferred_category": category, "method": inferred_method},
            )

        conflicts = self._detect_conflicts(fields, category)
        missing_fields, clarification_prompts = self._missing_and_clarifications(fields, image_path, conflicts)
        completeness = self._completeness_score(fields, image_path)

        structured_attributes = {
            "item_name": fields.get("item_name"),
            "category": category or "Other",
            "brand": fields.get("brand"),
            "color": fields.get("color"),
            "location": fields.get("location"),
            "has_image": bool(image_path),
            "has_private_details": bool((fields.get("private_details") or "").strip()),
            "description_length": len((fields.get("description") or "").strip()),
        }

        if conflicts:
            self.log_decision(
                investigation_id=investigation_id,
                user_id=user_id,
                stage="UNDERSTAND",
                subject_type=subject_type,
                subject_id=subject_id,
                decision="detected_report_conflicts",
                reasoning=f"Detected {len(conflicts)} potential conflict(s): {'; '.join(conflicts)}",
                observation=f"Completeness={completeness}, missing={missing_fields}",
                confidence=completeness,
                extra={"conflicts": conflicts, "missing_fields": missing_fields},
            )
        elif completeness < 0.45:
            self.log_decision(
                investigation_id=investigation_id,
                user_id=user_id,
                stage="UNDERSTAND",
                subject_type=subject_type,
                subject_id=subject_id,
                decision="clarification_recommended",
                reasoning=f"Report completeness is low ({completeness:.2f}); missing {missing_fields}.",
                observation=f"Generated {len(clarification_prompts)} clarification prompt(s).",
                confidence=completeness,
                extra={"missing_fields": missing_fields, "clarification_prompts": clarification_prompts},
            )
        else:
            self.log_decision(
                investigation_id=investigation_id,
                user_id=user_id,
                stage="UNDERSTAND",
                subject_type=subject_type,
                subject_id=subject_id,
                decision="structured_report_ready",
                reasoning=f"Report structured cleanly (completeness={completeness:.2f}, has_image={bool(image_path)}).",
                observation=f"Missing optional signals: {missing_fields or 'none'}.",
                confidence=completeness,
                extra={"structured_attributes": structured_attributes},
            )

        normalized_text = build_item_text({**fields, "category": category or "Other"})
        text_embedding = embed_text(normalized_text)
        image_embedding = embed_image(image_path) if image_path else None

        return {
            "category": category or "Other",
            "text_embedding": text_embedding,
            "image_embedding": image_embedding,
            "structured_attributes": structured_attributes,
            "completeness": completeness,
            "missing_fields": missing_fields,
            "conflicts": conflicts,
            "clarification_prompts": clarification_prompts,
        }
