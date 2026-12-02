"""
Ownership verification helper service for FindMate.

Generates non-leading challenge questions primarily from protected finder
`private_details` (never revealing the hidden answer in the question) and
grades claimant responses using hybrid deterministic semantic/lexical checks
plus optional LLM judgment. An LLM score alone is never treated as final proof.
"""
import re
from typing import Any, Dict, List

from rapidfuzz import fuzz

from app.services.embeddings import cosine_sim, embed_text
from app.services.llm_client import generate_json, is_llm_configured

QUESTION_SYSTEM_PROMPT = """
You generate private ownership verification questions for a found item.
You will be given:
1. LOST_PUBLIC_REPORT (what the claimant already disclosed)
2. FOUND_PRIVATE_DETAILS (hidden details supplied by the finder, NOT shown publicly)
3. FOUND_PUBLIC_REPORT

Rules:
- NEVER reveal or quote the hidden answer inside the question text.
- Ask concise, factual questions about private details (e.g., contents inside a bag/wallet, sticker design, lockscreen wallpaper, engraving text, keychain charm, serial suffix, hidden scratch/mark).
- Do NOT ask where/when the item was found.
- Return ONLY JSON array of objects: [{"question": "...", "ground_truth": "...", "detail_source": "private_details"}]
"""

GRADING_SYSTEM_PROMPT = """
Compare the claimant's answer against the protected ground truth.
Be lenient with phrasing/synonyms, strict on factual substance.
Return ONLY JSON: {"correct": true|false, "confidence": 0.0-1.0, "explanation": "short reason"}
"""


def _extract_deterministic_questions(
    lost_report: Dict[str, Any],
    found_report: Dict[str, Any],
    n: int,
) -> List[Dict[str, str]]:
    questions: List[Dict[str, str]] = []
    private_text = (found_report.get("private_details") or "").strip()
    lost_blob = " ".join(
        str(lost_report.get(k) or "") for k in ("item_name", "description", "brand", "color", "private_details")
    ).lower()

    if private_text:
        clauses = [
            c.strip(" .;,")
            for c in re.split(r"[;\n]+|(?<!\b[A-Za-z])\.(?=\s|$)|\band\b", private_text)
            if len(c.strip(" .;,")) >= 4
        ]
        for clause in clauses:
            low = clause.lower()
            if any(w in low for w in ("sticker", "decal", "patch")):
                q = "What specific sticker, decal, or emblem is on the item?"
            elif any(w in low for w in ("engraving", "initial", "name", "written", "signature", "monogram")):
                q = "What name, initials, or engraving appears on the item?"
            elif any(w in low for w in ("inside", "card", "cash", "receipt", "note", "pocket", "compartment", "content")):
                q = "What specific item or card is stored inside it?"
            elif any(w in low for w in ("wallpaper", "lockscreen", "screen", "password", "pin")):
                q = "Describe the lockscreen wallpaper or screen detail on the device."
            elif any(w in low for w in ("scratch", "dent", "crack", "chip", "scuff", "mark", "stain")):
                q = "Where is there a noticeable scratch, dent, or mark on the item?"
            elif any(w in low for w in ("keychain", "charm", "lanyard", "strap", "tag", "pin")):
                q = "What keychain, strap, or attachment is connected to it?"
            elif any(w in low for w in ("serial", "number", "code", "model")):
                q = "What partial serial number or identifying code is on the item?"
            else:
                q = "Describe a private distinguishing detail that only the true owner would know."

            if not any(existing["question"] == q for existing in questions):
                questions.append(
                    {
                        "question": q,
                        "ground_truth": clause,
                        "detail_source": "private_details",
                    }
                )
            if len(questions) >= n:
                return questions

    # Supplement from non-disclosed found attributes if needed
    if len(questions) < n and found_report.get("brand"):
        if found_report["brand"].lower() not in lost_blob:
            questions.append(
                {
                    "question": "What brand or manufacturer is marked on the item?",
                    "ground_truth": found_report["brand"],
                    "detail_source": "attribute",
                }
            )

    if len(questions) < n and found_report.get("color"):
        if found_report["color"].lower() not in lost_blob:
            questions.append(
                {
                    "question": "What is the primary or accent color of the item?",
                    "ground_truth": found_report["color"],
                    "detail_source": "attribute",
                }
            )

    if len(questions) < n:
        fallback_gt = private_text or found_report.get("description") or found_report.get("item_name") or ""
        questions.append(
            {
                "question": "Describe one unique internal or cosmetic detail that proves this item belongs to you.",
                "ground_truth": fallback_gt,
                "detail_source": "private_details" if private_text else "description",
            }
        )

    return questions[:n]


def _leaks_ground_truth(question: str, ground_truth: str) -> bool:
    q_low = question.lower()
    gt_tokens = [t for t in re.findall(r"[a-z0-9]{4,}", (ground_truth or "").lower())]
    if not gt_tokens:
        return False
    # Ignore generic words; check if specific nouns/values from private ground truth appear verbatim
    generic = {"item", "with", "from", "inside", "there", "that", "this", "have", "blue", "black", "white"}
    specific = [t for t in gt_tokens if t not in generic]
    if not specific:
        return False
    leaked = sum(1 for t in specific if t in q_low)
    return leaked >= max(2, len(specific))


def generate_verification_questions(
    lost_report: Dict[str, Any],
    found_report: Dict[str, Any],
    n: int = 2,
) -> List[Dict[str, str]]:
    if is_llm_configured():
        try:
            user_prompt = (
                f"LOST_PUBLIC_REPORT: {lost_report}\n"
                f"FOUND_PRIVATE_DETAILS: {found_report.get('private_details') or ''}\n"
                f"FOUND_PUBLIC_REPORT: { {k: v for k, v in found_report.items() if k != 'private_details'} }\n"
                f"Generate exactly {n} verification questions."
            )
            res = generate_json(QUESTION_SYSTEM_PROMPT, user_prompt)
            items = res if isinstance(res, list) else res.get("questions", [])
            cleaned: List[Dict[str, str]] = []
            for entry in items:
                if isinstance(entry, dict) and entry.get("question"):
                    gt = str(entry.get("ground_truth") or found_report.get("private_details") or "")
                    q_txt = str(entry["question"]).strip()
                    if not _leaks_ground_truth(q_txt, gt):
                        cleaned.append(
                            {
                                "question": q_txt,
                                "ground_truth": gt,
                                "detail_source": str(entry.get("detail_source") or "private_details"),
                            }
                        )
            if cleaned:
                return cleaned[:n]
        except Exception:
            pass

    return _extract_deterministic_questions(lost_report, found_report, n)


def grade_answer(
    question: str,
    ground_truth: str,
    claimant_answer: str,
) -> Dict[str, Any]:
    gt = (ground_truth or "").strip()
    ans = (claimant_answer or "").strip()

    if not ans or len(ans) < 2:
        return {
            "correct": False,
            "confidence": 0.95,
            "grading_method": "deterministic_validation",
            "explanation": "Answer is too short or empty.",
        }

    # Deterministic lexical & semantic check
    fuzz_ratio = fuzz.token_set_ratio(gt.lower(), ans.lower()) / 100.0 if gt else 0.0
    sem_sim = cosine_sim(embed_text(gt), embed_text(ans)) if gt else 0.0
    sem_val = sem_sim if sem_sim is not None else 0.0

    gt_tokens = {t for t in re.findall(r"[a-z0-9]{3,}", gt.lower())}
    ans_tokens = {t for t in re.findall(r"[a-z0-9]{3,}", ans.lower())}
    stop = {"the", "and", "with", "for", "that", "this", "from", "have", "has", "was", "are", "inside", "near"}
    gt_sig = gt_tokens - stop
    ans_sig = ans_tokens - stop
    token_overlap = (len(gt_sig & ans_sig) / len(gt_sig)) if gt_sig else 0.0

    combined_evidence = round(0.45 * sem_val + 0.35 * fuzz_ratio + 0.20 * token_overlap, 4)

    llm_verdict = None
    if is_llm_configured():
        try:
            llm_verdict = generate_json(
                GRADING_SYSTEM_PROMPT,
                f"Question: {question}\nGround Truth: {gt}\nClaimant Answer: {ans}",
            )
        except Exception:
            llm_verdict = None

    # Never rely solely on an LLM score: require corroboration from semantic/token signals
    if combined_evidence >= 0.62 or fuzz_ratio >= 0.78 or sem_val >= 0.68:
        is_correct = True
        conf = max(combined_evidence, fuzz_ratio, sem_val)
        explanation = (
            f"Claimant answer matches protected details "
            f"(semantic={sem_val:.2f}, lexical={fuzz_ratio:.2f})."
        )
    elif combined_evidence >= 0.44 or (llm_verdict and llm_verdict.get("correct") and combined_evidence >= 0.38):
        is_correct = False
        conf = 0.48  # Ambiguous band -> triggers retry or admin escalation
        explanation = (
            f"Answer is partially related or ambiguous "
            f"(semantic={sem_val:.2f}, lexical={fuzz_ratio:.2f}); needs clarification or review."
        )
    else:
        is_correct = False
        conf = round(max(0.75, 1.0 - combined_evidence), 4)
        explanation = (
            f"Claimant answer does not align with protected details "
            f"(semantic={sem_val:.2f}, lexical={fuzz_ratio:.2f})."
        )

    return {
        "correct": is_correct,
        "confidence": round(float(conf), 4),
        "grading_method": "hybrid_semantic_lexical" if not llm_verdict else "hybrid_semantic_llm",
        "explanation": explanation,
        "semantic_similarity": round(float(sem_val), 4),
        "lexical_similarity": round(float(fuzz_ratio), 4),
    }
