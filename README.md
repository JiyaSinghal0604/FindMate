# FindMate — Autonomous Lost & Found Investigation Agent

> **"An AI agent that investigates lost belongings and helps reunite them with their owners."**

FindMate is a re-engineered, production-structured autonomous multi-agent lost-and-found platform built with FastAPI, SQLAlchemy, Sentence Transformers, CLIP/visual feature descriptors, Pandas/NumPy hybrid evidence scoring, and React + Tailwind CSS.

*Attribution note: This repository was transformed from the `LostLink AI` hackathon starter baseline. See [`PROJECT_AUDIT.md`](./PROJECT_AUDIT.md) for the complete Phase 1–2 baseline audit and architectural improvements.*

---

## Core Architecture

### 1. Autonomous Multi-Agent System (`backend/app/agents/`)
- **CentralOrchestrator (`orchestrator.py`):** Manages persisted `Investigation` state across 12 lifecycle stages (`RECEIVE_GOAL → UNDERSTAND → PLAN → SELECT_AGENT → SELECT_TOOL → EXECUTE → OBSERVE → EVALUATE → REPLAN → VERIFY → REQUEST_HUMAN_APPROVAL → COMPLETED/ESCALATED`).
- **Agent 1 — `ReportUnderstandingAgent` (`report_understanding_agent.py`):** Extracts structured attributes, infers missing categories, computes completeness, detects conflicting descriptions (e.g., color/category contradictions), and issues clarification prompts.
- **Agent 2 — `InvestigationAgent` (`investigation_agent.py`):** Dynamically selects tools from `TOOL_REGISTRY` (`semantic_text_search`, `image_similarity`, `category_comparison`, `color_brand_comparison`, `location_proximity`, `time_proximity`, `candidate_ranking`, `evidence_comparison`) with bounded iterations, per-tool timeouts, retry limits, and duplicate-action prevention. Adapts strategy when photographs are omitted and **replans** when multiple close candidates compete.
- **Agent 3 — `OwnershipVerificationAgent` (`verification_agent.py`):** Generates private challenge questions from protected `private_details` without revealing hidden facts, grades answers using hybrid semantic + lexical checks (never trusting an LLM score alone), escalates ambiguous/suspicious claims, and routes passed claims to human admin handover approval.
- **Agent 4 — `NotificationFollowupAgent` (`notification_agent.py`):** Sends deduplicated (`event_key`) notifications, tracks pending verifications, issues follow-up reminders, and updates investigation completion status.

### 2. Hybrid Matching Engine (`backend/app/services/investigation_tools.py`)
All similarity scores are calculated deterministically in Python using `sentence-transformers` (`all-MiniLM-L6-v2`), CLIP / visual pixel descriptors, `pandas`, `numpy`, and `rapidfuzz`:
- Outputs `confidence_score` (explicitly treated as a hybrid similarity/compatibility index in `[0, 1]`, not a calibrated probability), `signal_scores`, `supporting_evidence`, `contradictory_evidence`, `missing_information`, and `explanation`.

### 3. Security & Role-Based Access Control
- JWT authentication (`python-jose` + `bcrypt`) with `user` and `admin` roles.
- Strict backend ownership checks (`403 Forbidden` for cross-user private report, match, verification, or investigation access).
- All `/admin/*` APIs enforce `require_admin` server-side.
- Protected `private_details` never exposed in public match summaries or verification questions.

---

## Exact Windows Setup & Launch Commands

### Prerequisites
- Python 3.10+ (tested on Python 3.13.7)
- Node.js 18+ and npm (tested on Node v24.14.1, npm 11.11.0)

### 1. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
```
*(Or using `uv`: `uv pip install --python .\.venv\Scripts\python.exe -r requirements.txt`)*

By default, `backend/.env` uses local SQLite (`sqlite:///./findmate.db`) so it starts immediately on Windows without external database setup, and automatically seeds the default admin account:
- **Admin Login URL:** `http://127.0.0.1:5173/admin/login`
- **Admin Dashboard URL:** `http://127.0.0.1:5173/admin`
- **Pending Handover Approvals URL:** `http://127.0.0.1:5173/admin/handovers`
- **Admin Email:** `admin@findmate.ai`
- **Admin Password:** `Admin@FindMate2026`

*(To use MySQL instead, set `DATABASE_URL=mysql+pymysql://user:pass@localhost:3306/findmate` in `backend/.env` and apply `database/schema.sql`.)*

### 2. Frontend Setup
```powershell
cd frontend
npm install
```

### 3. Run the Application (Two Terminals)

**Terminal 1 — Backend (`http://127.0.0.1:8000`):**
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Frontend (`http://127.0.0.1:5173`):**
```powershell
cd frontend
npm run dev
```

Open **`http://127.0.0.1:5173/`** in your browser. Vite proxies all `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## Running Tests & Build Checks

**Backend End-to-End Test Suite (Scenarios A–I):**
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests\test_findmate_e2e.py -v
```

**Frontend Production Build Check:**
```powershell
cd frontend
npm run build
```

---

## Project Structure

- `PROJECT_AUDIT.md` — Phase 1–2 baseline audit and verified findings
- `backend/main.py` — FastAPI application, lifespan DB/admin init, `/health`
- `backend/app/agents/` — `CentralOrchestrator`, `ReportUnderstandingAgent`, `InvestigationAgent`, `OwnershipVerificationAgent`, `NotificationFollowupAgent`
- `backend/app/services/` — `embeddings.py`, `investigation_tools.py`, `matching_engine.py`, `verification.py`, `llm_client.py`
- `backend/app/routers/` — `auth.py`, `items.py`, `matching.py`, `verification.py`, `notifications.py`, `agents.py`, `dashboard.py`, `chat.py`, `admin.py`
- `backend/tests/test_findmate_e2e.py` — End-to-end automated tests for Scenarios A–I
- `frontend/src/pages/` — Public (`Landing`, `HowItWorks`, `ReportLost`, `ReportFound`, `Login`, `Signup`), User (`Dashboard`, `MyLostReports`, `MyFoundReports`, `Matches`, `Verification`, `Notifications`, `Profile`, `AgentActivity`), and Admin (`AdminDashboard`, `AdminReports`, `AdminMatchQueue`, `AdminVerifications`, `AdminHandovers`, `AdminAuditLogs`)
