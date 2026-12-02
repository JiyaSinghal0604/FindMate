from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ChatLog, FoundItem, User
from app.schemas import ChatQuery, ChatResponse
from app.security import get_current_user
from app.services.embeddings import cosine_sim, embed_text
from app.services.llm_client import generate_json, generate_text, is_llm_configured

router = APIRouter(prefix="/chat", tags=["chat"])

EXTRACTION_PROMPT = """Extract search attributes from the user's lost/found query.
Return ONLY JSON: {"item_type": string|null, "color": string|null, "brand": string|null, "location": string|null, "keywords": [string]}"""


@router.post("", response_model=ChatResponse)
def chat_query(payload: ChatQuery, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    db.add(ChatLog(user_id=current_user.id, role="user", content=payload.message))
    db.commit()

    query_text = payload.message
    if is_llm_configured():
        try:
            extracted = generate_json(EXTRACTION_PROMPT, payload.message)
            parts = [
                extracted.get("item_type"),
                extracted.get("color"),
                extracted.get("brand"),
                extracted.get("location"),
                " ".join(extracted.get("keywords") or []),
            ]
            joined = ", ".join(filter(None, parts))
            if joined:
                query_text = joined
        except Exception:
            pass

    query_embedding = embed_text(query_text)
    candidates = db.query(FoundItem).filter(FoundItem.status != "resolved").all()

    scored = []
    for c in candidates:
        sim = cosine_sim(query_embedding, c.text_embedding) or 0.0
        scored.append((sim, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [(s, c) for s, c in scored[:5] if s >= 0.25]

    if not top:
        reply = (
            "I searched all open found-item reports, and no strong matches stood out yet. "
            "Submit a formal Lost Item report so FindMate's autonomous InvestigationAgent can continuously monitor incoming items."
        )
    else:
        summary_lines = [
            f"- {c.item_name} ({c.category or 'Item'}, {c.location_found or 'location unspecified'}) — {round(s * 100)}% semantic index"
            for s, c in top
        ]
        fallback_reply = f"Found {len(top)} potential match(es) in the open pool:\n" + "\n".join(summary_lines)
        reply = fallback_reply
        if is_llm_configured():
            try:
                reply = generate_text(
                    "You are FindMate's helpful investigation assistant. Summarize these public candidates concisely without inventing details.",
                    f"Query: {payload.message}\nCandidates:\n" + "\n".join(summary_lines),
                ).strip() or fallback_reply
            except Exception:
                reply = fallback_reply

    db.add(ChatLog(user_id=current_user.id, role="assistant", content=reply))
    db.commit()

    return {
        "reply": reply,
        "matches": [
            {
                "found_item_id": c.id,
                "item_name": c.item_name,
                "category": c.category,
                "location": c.location_found,
                "semantic_index": round(s, 4),
            }
            for s, c in top
        ],
    }
