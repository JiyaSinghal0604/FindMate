# PROJECT_AUDIT.md — Baseline Repository Audit (LostLink AI → FindMate)

This audit records the actual state of the cloned repository (`LostLink AI`) based on complete source inspection (Phase 1) and live execution/API testing (Phase 2).

---

## 1. License & Attribution Audit

- **License file:** None present in the repository root (`LICENSE` / `LICENSE.md` absent).
- **Existing attribution & notices:** `README.md` and `AGENTS.md` describe the codebase as *LostLink AI (24-Hour Hackathon Build)*. No copyright headers or third-party license notices exist in source files; existing notices/documentation will not be stripped or misrepresented.
- **Implication:** Since no explicit open-source license file exists in the cloned repository, retain attribution to the original LostLink AI baseline in documentation while clearly separating FindMate's newly engineered architecture, agents, UI, and features.

---

## 2. Technologies Actually Used

### Backend (`backend/`)
- **Web framework:** FastAPI (`main.py`), Uvicorn ASGI server
- **ORM / DB driver:** SQLAlchemy 2.0 + PyMySQL (`mysql+pymysql://...` default; `database/schema.sql` targets MySQL)
- **Auth / Security:** `python-jose` (HS256 JWT), `passlib[bcrypt]`, `OAuth2PasswordBearer`
- **Embeddings & Similarity:**
  - `sentence-transformers` (`all-MiniLM-L6-v2` for 384-d text embeddings, `clip-ViT-B-32` for 512-d image embeddings)
  - `numpy` (cosine similarity)
  - `rapidfuzz` (fuzzy string matching on brand and location strings)
  - `Pillow` (image loading)
- **LLM Clients (`backend/app/services/llm_client.py`):** Supports `gemini` (`google-generativeai`), `ollama`, `openrouter` (via `openai` SDK), and `openai`

### Frontend (`frontend/`)
- **Framework & Tooling:** React 18, Vite 5, React Router DOM v6, Tailwind CSS 3, Axios

---

## 3. Existing Application Architecture

```
React SPA (Vite :5173 -> proxy /api -> :8000)
   │
   ▼
FastAPI Routers (/auth, /items, /matches, /chat, /agents)
   │
   ├── /items/lost, /items/found ──► Orchestrator (sequential 4-step script)
   │       1. ReportAnalysisAgent.analyze()
   │       2. Save item + embeddings to DB
   │       3. MatchingAgent.evaluate_candidates() against ALL open opposite items
   │       4. NotificationAgent.notify_match() + (if score >= 0.80) VerificationAgent.start()
   │
   ├── /matches/{id}/verification/* ──► VerificationAgent + NotificationAgent
   ├── /chat ──► Direct LLM JSON extraction + cosine text search + LLM reply
   └── /agents/activity ──► Reads `agent_decisions` table
```

---

## 4. Audit Answers (Code Reality vs. Documentation)

1. **Which agents are genuinely implemented vs. doc-only?**
   - `ReportAnalysisAgent`, `MatchingAgent`, `VerificationAgent`, and `NotificationAgent` exist as Python classes inheriting `Agent` (`backend/app/agents/base.py`).
   - All four write rows to `agent_decisions`.
   - However, none use LangGraph or an autonomous planning loop; each implements a single fixed method.
2. **Is there an actual agent orchestrator?**
   - `Orchestrator` (`backend/app/agents/orchestrator.py`) is a **linear procedural coordinator** (`analyze` → `save` → `evaluate_candidates` → `_react_to_matches`). It does not maintain investigation state across turns, select agents dynamically, enforce budgets/timeouts, or iterate.
3. **Is there a genuine decision–action–observation loop?**
   - **No.** `MatchingAgent` loops over every open item in the opposite table and calls `compute_match(...)` once with fixed weights. There is no tool selection, no observation of intermediate evidence, and no replanning.
4. **Can agents dynamically select tools?**
   - **No.** Every candidate is scored by the exact same `compute_match()` function regardless of whether an image is missing, multiple ambiguous candidates exist, or metadata is sparse.
5. **Can agents evaluate intermediate results and replan?**
   - **No.** There is no evaluation step, no tie-breaking/disambiguation, and no replanning when confidence is ambiguous or a report is missing fields.
6. **Are lost and found reporting workflows both implemented?**
   - Partially. Both `POST /items/lost`, `POST /items/found`, `GET /items/lost`, `GET /items/found`, and React pages `ReportLost.jsx` / `ReportFound.jsx` exist, **but date/time submission crashes on SQLite** (and fails validation on empty strings), and there is no private identifying detail field separate from public description.
7. **Does authentication work?**
   - `POST /auth/signup`, `POST /auth/login`, and `GET /auth/me` work once dependencies are fixed.
8. **Does admin authentication and authorization work?**
   - **No.** There is no `role` / `is_admin` column, no admin login/seeding, and zero admin endpoints or UI pages.
9. **Does image matching work?**
   - `embed_image()` using `clip-ViT-B-32` works once downloaded, and `cosine_sim()` computes image cosine similarity. However, `ReportAnalysisAgent` and `MatchingAgent` do not adapt strategy when images are absent or corrupted.
10. **Does text matching work?**
    - `embed_text()` (`all-MiniLM-L6-v2`) and `compute_match()` work when dates are omitted.
11. **Does ownership verification work?**
    - **Broken without external LLM API key** and flawed even with one: `VerificationAgent.start()` throws an unhandled exception if no API key is configured, crashing `POST /items/lost` when `score >= 0.80`. Also, `FoundItem` has no separate `private_details` column, so `VerificationAgent` reads public `description` and blocks words like `"case"`, `"bag"`, `"where"`, `"location"` via a crude substring filter.
12. **Do notifications work?**
    - **Only partially (write-only).** `NotificationAgent` writes rows to `notifications` (falling back to template string if LLM fails), **but there is no `GET /notifications` or `PATCH /notifications/{id}/read` endpoint** (returns `404`), and no UI page to view notifications. Also `notify_match()` can create duplicate notifications on recompute/re-run.
13. **Does database persistence work?**
    - Fails out of the box if MySQL is not running locally (`localhost:3306`). Works with SQLite only if `date_lost`/`date_found` are omitted because `routers/items.py` passes raw strings into SQLAlchemy `Date`/`Time` columns.

---

## 5. Phase 2 Baseline Execution Log & Verified Results

### Environment & Dependency Errors Observed
1. **`pip install -r backend/requirements.txt` failed on Python 3.13.7 (Windows):**
   - `numpy==1.26.4` has no binary wheel for Python 3.13 and failed during `meson` source build with:
     `..\meson.build:28:4: ERROR: Problem encountered: NumPy requires GCC >= 8.4` (system MinGW GCC is `6.3.0`).
   - `backend/requirements.txt` omits `email-validator` (required by Pydantic `EmailStr` in `schemas.py`), and `passlib==1.7.4` requires `bcrypt==4.0.1` to avoid `bcrypt.__about__` errors on newer `bcrypt` releases.
2. **Backend startup with default configuration failed:**
   - Running `python -c "import main"` in `backend/` without `.env` or a running MySQL server raised at import time:
     `sqlalchemy.exc.OperationalError: (pymysql.err.OperationalError) (2003, "Can't connect to MySQL server on 'localhost' ([WinError 10061] No connection could be made because the target machine actively refused it)")`
3. **Frontend build & dev server:**
   - `npm install` and `npm run build` succeeded (`vite build` produced `dist/` in 11.53s).
   - Configured `frontend/vite.config.js` to bind `127.0.0.1:5173` (`strictPort: true`) and verified `http://127.0.0.1:5173/` returns `HTTP 200`.

### Verified Working Features (Tested via `TestClient` with SQLite + Python 3.13 compatible packages)
- `GET /` → `200 {"status": "LostLink AI backend running"}`
- `POST /auth/signup`, `POST /auth/login`, `GET /auth/me` → `200` (with valid JWT issuance and verification)
- `POST /items/found` (without `date_found`/`time_found`, with `.jpeg` image) → `200`, generates `all-MiniLM-L6-v2` text embedding and `clip-ViT-B-32` image embedding
- `POST /items/lost` (without `date_lost`/`time_lost`, candidate match score `0.7725`) → `200`, writes `Match` row and 5 `AgentDecision` rows
- `GET /matches` (for involved user) → `200`, returns candidate match with `match_reasons`
- `GET /agents/activity` → `200`, returns persisted `AgentDecision` rows

### Broken Features (Observed Failures)
1. **Report submission with date/time fields crashes:**
   - `POST /items/found` and `POST /items/lost` with `date_found="2026-12-01"`, `time_found="14:30"` raised:
     `sqlalchemy.exc.StatementError: (builtins.TypeError) SQLite Date type only accepts Python date objects as input.`
2. **Auto-verify path crashes `POST /items/lost` without LLM credentials:**
   - Submitting a lost item matching a found item with `score >= 0.80` triggered `auto_verify` → `VerificationAgent.start()` → `llm_client.generate_text()` → uncaught `openai.OpenAIError: Missing credentials...` causing HTTP 500 on item submission (`Orchestrator.handle_new_lost_report` lacks error isolation and deterministic fallback).
3. **`POST /chat` crashes without LLM credentials:**
   - Raised uncaught `openai.OpenAIError: Missing credentials...`.
4. **Documented endpoints return `404 Not Found`:**
   - `GET /notifications` → `404`
   - `GET /dashboard/summary` → `404`
   - `POST /matches/{match_id}/recompute` → `404` (documented in README, absent in code)
   - `GET /items/lost/{id}`, `GET /items/found/{id}` → `404` (documented in README, absent in code)
5. **Frontend login/logout state reactivity bug:**
   - `Navbar.jsx` checks `localStorage.getItem('token')` only on render without auth context, and `Matches.jsx` calls `POST /matches/{id}/verification/start` every time a match is clicked, wiping previous verification questions and attempts (`VerificationQuestion.delete()`).
6. **Frontend error handling gaps:**
   - `ReportLost.jsx` and `ReportFound.jsx` silently ignore/hide API errors (no error banner shown to user) and navigate away or swallow exceptions.

---

## 6. Missing Features (Required for FindMate)

- Separate `private_details` field for both lost and found reports (hidden from public match views and used safely for ownership verification).
- Genuine autonomous multi-agent investigation engine (`InvestigationState`, tool registry, dynamic tool selection, observe–evaluate–replan loop, budget/iteration/timeout/duplicate-action guards, structured trace persistence).
- Dedicated `ReportUnderstandingAgent`, `InvestigationAgent`, `OwnershipVerificationAgent`, and `NotificationFollowupAgent`.
- Investigation tracking per report/match, user notifications API & UI, user profile page, and separate My Lost Reports / My Found Reports / Verification views.
- Complete Admin system: Admin role, backend RBAC enforcement, Admin Dashboard, Report Management, Match Investigation Queue, Agent Activity Monitor, Verification Review, Handover Approval, and Audit Logs.
- Public pages: Landing page, How It Works, public/guided report flows, and FindMate branding/design system.

---

## 7. Security Problems Identified

1. **IDOR (Insecure Direct Object Reference) on Match & Verification endpoints — Verified:**
   - `GET /matches/{match_id}` returned `200` to an unrelated user (`eve@test.edu`) who owns neither the lost item nor the found item.
   - `GET /matches/{match_id}/verification/status` returned `200` to `eve@test.edu`.
   - `POST /matches/{match_id}/verification/start` and `POST /matches/{match_id}/verification/answer` also lack ownership checks — any authenticated user can start verification on someone else's match (wiping existing questions!) or submit answers.
2. **Global un-scoped Agent Activity feed:**
   - `GET /agents/activity` returns all `AgentDecision` rows across all users without scoping to the user's own items/matches (or requiring admin role).
3. **No Admin role or RBAC:**
   - No `role` field on `User` and no server-side authorization guards.
4. **Weak JWT & CORS defaults:**
   - `config.py` defaults `jwt_secret = "dev-secret"`.
   - `main.py` configures `CORSMiddleware(allow_origins=["*"], allow_credentials=True)` (invalid/unsafe CORS combination).
5. **Unrestricted file upload:**
   - `_save_image()` accepts any extension/file size from `image.filename` without validating MIME type, extension allowlist, image integrity, or max byte size.
6. **Silent PII exposure risk & verification wipe:**
   - Clicking a match in `Matches.jsx` unconditionally calls `verification/start` which deletes prior `VerificationQuestion` and `VerificationAttempt` records.

---

## 8. Reusable Components

- `backend/app/services/embeddings.py`: `all-MiniLM-L6-v2` text embedding and `clip-ViT-B-32` image embedding + cosine similarity functions (reusable once wrapped with safe error handling and caching).
- `backend/app/services/matching_engine.py`: Color alias mapping, `rapidfuzz` brand/location helpers, time proximity decay (will be refactored into modular investigation tools and upgraded hybrid scorer with Pandas/NumPy).
- `backend/app/security.py`: Bcrypt password hashing and JWT token helpers (to be extended with role claims, `require_admin`, and stricter secret handling).
- `backend/uploads/` sample images: Real test fixtures for image similarity testing.

---

## 9. Recommended Architecture & Development Priorities for FindMate

### Architecture
- **Database:** Default to zero-setup local SQLite (`findmate.db`) for effortless Windows/local launch while remaining 100% compatible with MySQL/PostgreSQL via `DATABASE_URL`. Add tables for `investigations`, `agent_step_logs` (or rich structured `agent_decisions` + `investigation_steps`), `handover_approvals`, and `audit_logs`, plus `role`, `private_details`, `report_analysis` fields.
- **Autonomous Multi-Agent Core (`backend/app/agents/`):**
  - `ReportUnderstandingAgent`: Extracts structured attributes, detects missing fields & contradictions, scores completeness, asks targeted clarification questions.
  - `InvestigationAgent`: Dynamic tool-using loop (Perceive → Plan → Select Tool → Execute Tool → Observe → Evaluate → Replan → Decide/Escalate) with explicit tool registry (`semantic_text_search`, `image_similarity`, `category_comparison`, `color_brand_comparison`, `location_proximity`, `time_proximity`, `candidate_ranking`, `evidence_comparison`), iteration/timeout/retry/duplicate-action guards, and deterministic Python scoring.
  - `OwnershipVerificationAgent`: Generates private challenge questions from protected `private_details` (never leaking hidden facts), evaluates semantic equivalence, flags ambiguity/suspicious attempts, escalates to admin review (never treats LLM score alone as final proof).
  - `NotificationFollowupAgent`: Deduplicated notifications, pending-verification tracking, stale-case reminder generation, and investigation status updates.
  - `CentralOrchestrator`: Coordinates the 12-stage lifecycle (`RECEIVE GOAL → UNDERSTAND → PLAN → SELECT AGENT → SELECT TOOL → EXECUTE → OBSERVE → EVALUATE → REPLAN → VERIFY → REQUEST HUMAN APPROVAL → COMPLETE OR ESCALATE`) with persisted `Investigation` state.
- **Security & Admin RBAC:** Strict ownership checks on every user item/match/verification/notification endpoint; backend-enforced `require_admin` dependency on all `/admin/*` endpoints; secure upload validation; CORS origin allowlist.
- **Frontend (`frontend/`):** Complete FindMate redesign (dark navy `#0B1120` + crisp light neutral `#F8FAFC` surfaces, indigo/blue/violet accents) with Public pages, User workspace, and separate Admin portal including a live, filterable, stateful Agent Activity Monitor.

### Development Priorities
1. **Priority 1:** Core config, DB schema/models (with SQLite default + migrations/auto-init + admin seed), security & RBAC.
2. **Priority 2:** Hybrid matching tools (Sentence Transformers + CLIP + NumPy/Pandas + geo/time/metadata) and genuine autonomous multi-agent orchestrator with persisted step-by-step investigation traces.
3. **Priority 3:** Complete User, Verification, Notification, Investigation, and Admin backend APIs.
4. **Priority 4:** Full FindMate frontend UI (Public + User + Admin + Agent Activity Monitor).
5. **Priority 5:** End-to-end automated & live server verification (Scenarios A–I + frontend build + live browser/HTTP checks) and comprehensive `README.md`.
