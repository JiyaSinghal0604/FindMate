# LostLink AI — Agent Architecture

LostLink AI is implemented as a **multi-agent system**, not a single AI feature
bolted onto a CRUD app. Each agent perceives state, makes an autonomous
decision at a real branch point, acts on it, and logs its reasoning — every
decision is inspectable after the fact via `GET /agents/activity` (and the
"Agent Activity" page in the frontend).

## The agents

### 1. ReportAnalysisAgent
`backend/app/agents/report_analysis_agent.py`

Turns a raw report into a searchable item record.

**Autonomous decisions it makes:**
- Infers the item's category via an LLM call when the reporter left it blank,
  rather than leaving that signal missing.
- Scores the report's "completeness" (0–1) using its own heuristic (does it
  have a real description, color, brand, location, photo) and **flags** thin
  reports as unreliable for matching, with a concrete suggestion — instead of
  silently embedding four words and pretending confidence it doesn't have.

### 2. MatchingAgent
`backend/app/agents/matching_agent.py`

Scores a new report against the opposite pool using the weighted multi-signal
engine, then decides what the score *means*.

**Autonomous decisions it makes:**
- **Discard** — below the minimum confidence floor, not worth storing.
- **Candidate** — worth surfacing to the user's dashboard for manual review.
- **Auto-verify** — confidence ≥ 0.80: confident enough that the agent starts
  ownership verification itself, without either user clicking anything.

This tiering is a real branch, not a fixed pipeline stage — the same scoring
code produces very different downstream behavior depending on what the agent
decides the number means.

### 3. VerificationAgent
`backend/app/agents/verification_agent.py`

Owns the ownership-verification loop end to end.

**Autonomous decisions it makes:**
- **Rigor level** — how many challenge questions to ask (1–3), scaled
  inversely to the match's confidence score. A 92% match needs less scrutiny
  than a 58% one.
- **Grading** — semantic (not string) correctness judgment per answer.
- **Outcome** — connect (all questions passed), reject (a confidently-wrong
  answer), or treat a borderline-wrong answer as ambiguous and allow a retry
  rather than failing the claim outright.

### 4. NotificationAgent
`backend/app/agents/notification_agent.py`

Reacts to what the other agents decided.

**Autonomous decisions it makes:**
- **Urgency/framing** — an auto-verify-tier match gets a different,
  higher-urgency message than a routine candidate match; the message itself
  is drafted per-event, not a static template string.

### Orchestrator
`backend/app/agents/orchestrator.py`

Sequences the four agents on every new report event. Routers call
`handle_new_lost_report` / `handle_new_found_report` exactly once; everything
after that — analysis → matching → tiering → (maybe) auto-verification →
notification — happens based on what each agent decided, not a hardcoded
script. This is what makes it one *system* instead of four independent
functions someone has to remember to call in order.

## Evidence trail

Every decision above writes a row to `agent_decisions`
(`agent_name, decision, reasoning, confidence, subject_type/id, created_at`).
This is deliberate: "agentic" should be demonstrable, not just asserted in a
slide. `GET /agents/activity` returns the live feed, and the frontend's
**Agent Activity** page renders it filterable by agent — that's the single
best thing to pull up live during judging.

## Demo script suggestion

1. Submit a found item report with a strong description + photo.
2. Submit a matching lost item report.
3. Immediately open **Agent Activity** — you'll see: ReportAnalysisAgent's
   completeness call, MatchingAgent's tier decision, and (if confidence
   cleared 0.80) VerificationAgent already having generated questions and
   NotificationAgent having drafted a message — all before you touched
   anything else.
