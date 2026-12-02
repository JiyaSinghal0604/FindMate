"""
Agent 2: InvestigationAgent (Primary Autonomous Agent)

Executes a genuine Plan -> Select Tool -> Execute -> Observe -> Evaluate -> Replan
loop over an InvestigationState. Never calls a fixed hardcoded sequence of tools:
- Inspects target report attributes (image presence, metadata completeness, conflicts).
- Dynamically picks the next most informative tool from TOOL_REGISTRY.
- Adapts strategy when a report lacks a photo (skips image-to-image, prioritizes text/metadata).
- Detects ambiguous multi-candidate clusters and replans with discriminating tools
  instead of automatically picking the first result.
- Evaluates contradictory evidence before allowing auto-verification.
"""
from typing import Any, Dict, List, Optional

from app.agents.base import Agent
from app.config import settings
from app.models import Investigation, Match
from app.services.investigation_tools import SafeToolRunner, normalize_item_dict
from app.services.llm_client import generate_json, is_llm_configured

PLANNER_SYSTEM_PROMPT = """You are FindMate's autonomous InvestigationAgent planner.
Choose the single most informative next tool from the allowlist based on current state.
Allowlist: semantic_text_search, image_similarity, category_comparison, color_brand_comparison,
location_proximity, time_proximity, candidate_ranking, evidence_comparison, stop.
Return ONLY JSON: {"next_tool": "<tool_or_stop>", "reason": "<short reason>"}"""


class InvestigationAgent(Agent):
    name = "InvestigationAgent"

    def _select_next_tool(
        self,
        *,
        target: Dict[str, Any],
        candidates: List[Dict[str, Any]],
        collected: Dict[str, Any],
        runner: SafeToolRunner,
        shortlist_ids: Optional[List[int]],
        ambiguity_detected: bool,
        iteration: int,
    ) -> tuple[str, str, Optional[List[int]]]:
        """
        Select the next tool dynamically from current observations.
        If an external LLM is configured, consult it as an advisor and validate
        its choice against the allowlist and duplicate-action guard; otherwise use
        our deterministic state-aware policy planner.
        """
        has_image = target.get("image_embedding") is not None
        candidates_with_image = any(c.get("image_embedding") is not None for c in candidates)
        has_text = bool((target.get("description") or "").strip()) or bool(target.get("item_name"))
        has_color_or_brand = bool(target.get("color") or target.get("brand"))
        has_location = bool(target.get("location"))
        has_date = target.get("event_date") is not None
        has_category = bool(target.get("category"))

        # Check deterministic policy first so we know valid unexecuted tools
        available_tools: List[str] = []
        if has_text and not runner.has_executed("semantic_text_search", None):
            available_tools.append("semantic_text_search")
        if has_image and candidates_with_image and not runner.has_executed("image_similarity", shortlist_ids):
            available_tools.append("image_similarity")
        if has_category and not runner.has_executed("category_comparison", shortlist_ids):
            available_tools.append("category_comparison")
        if has_color_or_brand and not runner.has_executed("color_brand_comparison", shortlist_ids):
            available_tools.append("color_brand_comparison")
        if has_location and not runner.has_executed("location_proximity", shortlist_ids):
            available_tools.append("location_proximity")
        if has_date and not runner.has_executed("time_proximity", shortlist_ids):
            available_tools.append("time_proximity")

        # 1. If target has image AND sparse text description, lead with visual similarity!
        if iteration == 1 and has_image and candidates_with_image and len((target.get("description") or "").strip()) < 15:
            return (
                "image_similarity",
                "Target report has an image but minimal text description; prioritizing CLIP visual similarity search first.",
                None,
            )

        # 2. Lead with semantic text search when text exists
        if "semantic_text_search" in available_tools:
            return (
                "semantic_text_search",
                "Target report contains descriptive text; running SentenceTransformer semantic search across open pool.",
                None,
            )

        # 3. Evaluate visual similarity ONLY when target actually has an image (Scenario B adapts when missing!)
        if has_image and candidates_with_image and not runner.has_executed("image_similarity", shortlist_ids):
            return (
                "image_similarity",
                "Both target and pool contain photographs; computing CLIP image similarity to cross-verify visual appearance.",
                shortlist_ids,
            )

        # 4. Run category comparison early to prune unrelated items
        if "category_comparison" in available_tools:
            return (
                "category_comparison",
                "Comparing item categories to distinguish exact/related matches from incompatible types.",
                shortlist_ids,
            )

        # 5. If we haven't ranked candidates yet, run candidate_ranking before deciding on deeper tools
        if "candidate_ranking" not in collected:
            return (
                "candidate_ranking",
                "Aggregating initial signals into a ranked candidate table to inspect score separation and ambiguity.",
                shortlist_ids,
            )

        # 6. If ambiguity was detected or more metadata signals can sharpen separation, run discriminating tools
        if ambiguity_detected or len(collected.get("candidate_ranking", {}).get("ranked", [])) > 0:
            if "color_brand_comparison" in available_tools:
                reason = (
                    "Multiple close candidates detected; invoking color & brand comparison to break ambiguity."
                    if ambiguity_detected
                    else "Checking color and brand signals to validate top candidate(s)."
                )
                return ("color_brand_comparison", reason, shortlist_ids)

            if "location_proximity" in available_tools:
                reason = (
                    "Candidates remain close; checking campus location proximity to disambiguate."
                    if ambiguity_detected
                    else "Evaluating location compatibility on shortlisted candidates."
                )
                return ("location_proximity", reason, shortlist_ids)

            if "time_proximity" in available_tools:
                return (
                    "time_proximity",
                    "Evaluating chronological plausibility and time proximity between lost and found dates.",
                    shortlist_ids,
                )

            # Cross-modal CLIP check during replanning if target lacked image but candidates have photos
            if (
                ambiguity_detected
                and not has_image
                and candidates_with_image
                and not runner.has_executed("image_similarity", shortlist_ids)
            ):
                return (
                    "image_similarity",
                    "Replanning for ambiguous candidates without target photo: using cross-modal CLIP text-to-image check.",
                    shortlist_ids,
                )

        # 7. Re-rank if new signals arrived since the last ranking
        if collected.get("_dirty_since_rank"):
            return (
                "candidate_ranking",
                "Re-ranking shortlisted candidates with newly collected metadata/context signals.",
                shortlist_ids,
            )

        # 8. Final deep evidence comparison on viable shortlist
        if shortlist_ids and not runner.has_executed("evidence_comparison", shortlist_ids):
            return (
                "evidence_comparison",
                "Performing detailed pairwise evidence audit (supporting, contradictory, missing signals) on top candidates.",
                shortlist_ids,
            )

        # Optional LLM advisor check when extra tools remain
        if is_llm_configured() and available_tools:
            try:
                summary = {
                    "target_has_image": has_image,
                    "ambiguity_detected": ambiguity_detected,
                    "available_tools": available_tools,
                    "tools_already_run": list(collected.keys()),
                }
                suggestion = generate_json(PLANNER_SYSTEM_PROMPT, str(summary))
                chosen = suggestion.get("next_tool")
                if chosen in available_tools:
                    return (
                        chosen,
                        str(suggestion.get("reason") or f"LLM planner selected {chosen}."),
                        shortlist_ids,
                    )
            except Exception:
                pass

        return ("stop", "Sufficient evidence gathered across available non-redundant signals.", shortlist_ids)

    def investigate(
        self,
        *,
        investigation: Investigation,
        new_item: Any,
        candidates_orm: List[Any],
        direction: str,
    ) -> Dict[str, Any]:
        """
        Run the bounded, stateful investigation loop on `new_item` against `candidates_orm`.
        Returns {"decisions": [...], "ambiguous_candidates": bool, "escalation_reason": str|None}
        """
        target = normalize_item_dict(new_item, direction)
        opposite_kind = "found" if direction == "lost" else "lost"
        candidates = [normalize_item_dict(c, opposite_kind) for c in candidates_orm]

        if not candidates:
            investigation.current_stage = "COMPLETED"
            investigation.status = "completed"
            investigation.termination_reason = "No open opposite-pool reports available to investigate."
            self.log_decision(
                investigation_id=investigation.id,
                user_id=target["user_id"],
                stage="OBSERVE",
                subject_type=f"{direction}_item",
                subject_id=target["id"],
                decision="no_candidates_in_pool",
                reasoning="Opposite report pool has 0 open items. Report indexed and awaiting future submissions.",
                confidence=1.0,
            )
            self.db.commit()
            return {"decisions": [], "ambiguous_candidates": False, "escalation_reason": None}

        # Initial plan logged
        has_image = target.get("image_embedding") is not None
        initial_strategy = (
            "Multimodal investigation (image + semantic text + metadata)"
            if has_image
            else "Adapted no-image strategy (semantic text + category/color/brand + spatial/temporal)"
        )
        plan_notes = [
            {"step": 1, "focus": initial_strategy},
            {"step": 2, "focus": "Rank candidates and check for multi-candidate ambiguity"},
            {"step": 3, "focus": "Run discriminating evidence audit and decide tier/escalation"},
        ]
        investigation.plan = plan_notes
        investigation.current_stage = "PLAN"

        self.log_decision(
            investigation_id=investigation.id,
            user_id=target["user_id"],
            stage="PLAN",
            subject_type=f"{direction}_item",
            subject_id=target["id"],
            decision="adapted_no_image_strategy" if not has_image else "multimodal_strategy_planned",
            reasoning=(
                f"Planned investigation against {len(candidates)} open {opposite_kind} item(s). "
                + (
                    "No photograph provided on target report — skipping direct image-to-image comparison and prioritizing text + metadata signals."
                    if not has_image
                    else "Target report includes photograph — enabling CLIP visual + semantic text pipeline."
                )
            ),
            extra={"pool_size": len(candidates), "has_image": has_image, "plan": plan_notes},
        )

        runner = SafeToolRunner(
            timeout_seconds=settings.tool_timeout_seconds,
            max_retries=settings.max_tool_retries,
        )
        collected: Dict[str, Any] = {}
        tools_used: List[str] = []
        shortlist_ids: Optional[List[int]] = None
        ambiguity_detected = False
        replan_count = 0

        max_iters = investigation.max_iterations or settings.max_investigation_iterations
        for iteration in range(1, max_iters + 1):
            investigation.iteration_count = iteration
            investigation.current_stage = "SELECT_TOOL"

            tool_name, select_reason, scope_ids = self._select_next_tool(
                target=target,
                candidates=candidates,
                collected=collected,
                runner=runner,
                shortlist_ids=shortlist_ids,
                ambiguity_detected=ambiguity_detected,
                iteration=iteration,
            )

            if tool_name == "stop":
                break

            try:
                allow_repeat = tool_name == "candidate_ranking"
                investigation.current_stage = "EXECUTE"
                output, elapsed_ms = runner.run(
                    tool_name,
                    target=target,
                    candidates=candidates,
                    candidate_ids=scope_ids,
                    collected_signals=collected,
                    allow_repeat=allow_repeat,
                )
            except Exception as exc:
                self.log_decision(
                    investigation_id=investigation.id,
                    user_id=target["user_id"],
                    stage="EXECUTE",
                    subject_type=f"{direction}_item",
                    subject_id=target["id"],
                    selected_tool=tool_name,
                    reason_for_selection=select_reason,
                    decision="tool_error_recovered",
                    reasoning=f"Tool '{tool_name}' encountered an error and was safely skipped: {exc}",
                )
                continue

            collected[tool_name] = output
            tools_used.append(tool_name)
            if tool_name != "candidate_ranking":
                collected["_dirty_since_rank"] = True
            else:
                collected["_dirty_since_rank"] = False

            # Summarize tool output & formulate observation
            observation = ""
            replan_note = None
            next_decision = "continue_investigation"

            if tool_name == "semantic_text_search":
                top = output.get("top_candidates", [])
                best_txt = top[0]["text_score"] if top else 0.0
                observation = f"Evaluated {output['evaluated_count']} item(s); top semantic text similarity={best_txt:.2f}."
                # Narrow shortlist to top candidates that have reasonable semantic relevance OR all if pool small
                if len(candidates) > 5 and top:
                    shortlist_ids = [t["id"] for t in top if t["text_score"] >= 0.25] or [t["id"] for t in top[:3]]
                else:
                    shortlist_ids = [c["id"] for c in candidates]

            elif tool_name == "image_similarity":
                top = output.get("top_candidates", [])
                best_img = top[0]["image_score"] if top else None
                observation = (
                    f"CLIP visual comparison completed ({len(top)} scored); best visual score={best_img:.2f}."
                    if best_img is not None
                    else "Visual comparison skipped/unavailable due to missing photos on candidates."
                )
                if shortlist_ids is None:
                    shortlist_ids = [c["id"] for c in candidates[:5]]

            elif tool_name == "category_comparison":
                matches = sum(1 for v in output.get("scores", {}).values() if v is not None and v >= 0.55)
                observation = f"Category comparison found {matches} compatible candidate(s)."

            elif tool_name == "color_brand_comparison":
                col_matches = sum(1 for v in output.get("color_scores", {}).values() if v is not None and v >= 0.8)
                brd_matches = sum(1 for v in output.get("brand_scores", {}).values() if v is not None and v >= 0.8)
                observation = f"Color matched on {col_matches} candidate(s); brand matched on {brd_matches}."

            elif tool_name == "location_proximity":
                loc_hits = sum(1 for v in output.get("scores", {}).values() if v is not None and v >= 0.75)
                observation = f"Location proximity identified {loc_hits} nearby/same-zone candidate(s)."

            elif tool_name == "time_proximity":
                conflicts = sum(1 for v in output.get("statuses", {}).values() if v == "chronological_conflict")
                observation = f"Time proximity checked ({conflicts} chronological conflict(s))."

            elif tool_name == "candidate_ranking":
                ranked = output.get("ranked", [])
                viable = [r for r in ranked if r["overall_score"] >= settings.match_min_score]
                ambiguity_detected = bool(output.get("ambiguous_cluster"))
                gap = output.get("top_score_gap")

                if viable:
                    shortlist_ids = [r["candidate_id"] for r in viable[:3]]
                elif ranked:
                    shortlist_ids = [ranked[0]["candidate_id"]]

                if ambiguity_detected:
                    replan_count += 1
                    next_decision = "replan_disambiguate_candidates"
                    replan_note = (
                        f"Detected {len(viable)} close candidates (top score gap={gap}). "
                        "Replanning to gather additional discriminating metadata/context before deciding."
                    )
                    observation = (
                        f"Ranked {len(ranked)} candidate(s); {len(viable)} viable with tight cluster "
                        f"(top={viable[0]['overall_score']:.2f}, second={viable[1]['overall_score']:.2f})."
                    )
                else:
                    top_sc = ranked[0]["overall_score"] if ranked else 0.0
                    observation = f"Ranked {len(ranked)} candidate(s); top hybrid score={top_sc:.2f}, viable={len(viable)}."

            elif tool_name == "evidence_comparison":
                evals = output.get("evaluations", {})
                observation = f"Audited supporting, contradictory, and missing evidence for {len(evals)} shortlisted candidate(s)."
                next_decision = "finalize_match_tiers"

            compact_output = {
                k: v
                for k, v in output.items()
                if k in ("tool", "evaluated_count", "viable_count", "ambiguous_cluster", "top_score_gap", "top_candidates")
            }
            if tool_name == "candidate_ranking":
                compact_output["top_ranked"] = [
                    {"candidate_id": r["candidate_id"], "item_name": r["item_name"], "overall_score": r["overall_score"]}
                    for r in output.get("ranked", [])[:3]
                ]

            investigation.current_stage = "REPLAN" if replan_note else "EVALUATE"
            self.log_decision(
                investigation_id=investigation.id,
                user_id=target["user_id"],
                stage=investigation.current_stage,
                subject_type=f"{direction}_item",
                subject_id=target["id"],
                selected_tool=tool_name,
                reason_for_selection=select_reason,
                tool_input={"candidate_ids": scope_ids},
                tool_output=compact_output,
                observation=observation,
                decision=next_decision,
                reasoning=select_reason,
                replan_note=replan_note,
                duration_ms=elapsed_ms,
            )

            if tool_name == "evidence_comparison":
                break

        # Ensure final evidence_comparison exists for viable shortlist if loop hit max_iters early
        if "evidence_comparison" not in collected:
            final_ids = shortlist_ids or [c["id"] for c in candidates[:3]]
            output, elapsed_ms = runner.run(
                "evidence_comparison",
                target=target,
                candidates=candidates,
                candidate_ids=final_ids,
                allow_repeat=True,
            )
            collected["evidence_comparison"] = output
            tools_used.append("evidence_comparison")
            self.log_decision(
                investigation_id=investigation.id,
                user_id=target["user_id"],
                stage="EVALUATE",
                subject_type=f"{direction}_item",
                subject_id=target["id"],
                selected_tool="evidence_comparison",
                reason_for_selection="Performing final evidence audit on shortlisted candidates at iteration cap.",
                tool_input={"candidate_ids": final_ids},
                tool_output={"evaluated_count": len(output.get("evaluations", {}))},
                observation=f"Audited {len(output.get('evaluations', {}))} shortlisted candidate(s).",
                decision="finalize_match_tiers",
                reasoning="Final pairwise evidence comparison completed.",
                duration_ms=elapsed_ms,
            )

        evaluations = collected["evidence_comparison"].get("evaluations", {})
        sorted_evals = sorted(evaluations.values(), key=lambda e: e["overall_score"], reverse=True)

        # Persist viable matches and decide tier per candidate
        viable_evals = [e for e in sorted_evals if e["overall_score"] >= settings.match_min_score]
        still_ambiguous = (
            len(viable_evals) >= 2
            and abs(viable_evals[0]["overall_score"] - viable_evals[1]["overall_score"]) < 0.06
        )

        decisions: List[Dict[str, Any]] = []
        for idx, ev in enumerate(viable_evals):
            cid = ev["candidate_id"]
            lost_id = target["id"] if direction == "lost" else cid
            found_id = cid if direction == "lost" else target["id"]
            score = ev["overall_score"]
            has_contradictions = len(ev["contradictory_evidence"]) > 0

            # Autonomous tiering decision:
            # Never auto-verify if multiple candidates are still tied/ambiguous OR strong contradictions exist!
            if still_ambiguous:
                tier = "ambiguous_candidate"
                reasoning = (
                    f"Score {score:.2f} is viable, but candidate #{idx + 1} lies within 0.06 of a competing candidate; "
                    "holding for comparative review rather than auto-verifying the first result."
                )
            elif score >= settings.auto_verify_threshold and not has_contradictions:
                tier = "auto_verify"
                reasoning = (
                    f"Hybrid index {score:.2f} clears {settings.auto_verify_threshold:.2f} with zero contradictions — "
                    "initiating ownership verification automatically."
                )
            elif score >= settings.auto_verify_threshold and has_contradictions:
                tier = "candidate_with_conflicts"
                reasoning = (
                    f"Hybrid index {score:.2f} is high, but {len(ev['contradictory_evidence'])} contradiction(s) detected — "
                    "surfacing as candidate for manual/verification review instead of auto-escalating blindly."
                )
            else:
                tier = "candidate"
                reasoning = (
                    f"Hybrid index {score:.2f} clears minimum floor {settings.match_min_score:.2f} — "
                    "surfaced as candidate match."
                )

            existing = (
                self.db.query(Match)
                .filter(Match.lost_item_id == lost_id, Match.found_item_id == found_id)
                .first()
            )
            if existing:
                existing.investigation_id = investigation.id
                existing.confidence_score = score
                existing.signal_scores = ev["signal_scores"]
                existing.supporting_evidence = ev["supporting_evidence"]
                existing.contradictory_evidence = ev["contradictory_evidence"]
                existing.missing_information = ev["missing_information"]
                existing.match_reasons = ev["match_reasons"]
                existing.explanation = ev["explanation"]
                match_row = existing
            else:
                match_row = Match(
                    investigation_id=investigation.id,
                    lost_item_id=lost_id,
                    found_item_id=found_id,
                    confidence_score=score,
                    signal_scores=ev["signal_scores"],
                    supporting_evidence=ev["supporting_evidence"],
                    contradictory_evidence=ev["contradictory_evidence"],
                    missing_information=ev["missing_information"],
                    match_reasons=ev["match_reasons"],
                    explanation=ev["explanation"],
                    status="pending",
                )
                self.db.add(match_row)
                self.db.flush()

            self.log_decision(
                investigation_id=investigation.id,
                user_id=target["user_id"],
                stage="EVALUATE",
                subject_type="match",
                subject_id=match_row.id,
                decision=tier,
                reasoning=reasoning,
                confidence=score,
                extra={
                    "signal_scores": ev["signal_scores"],
                    "supporting_count": len(ev["supporting_evidence"]),
                    "contradictory_count": len(ev["contradictory_evidence"]),
                },
            )
            decisions.append({"match": match_row, "tier": tier, "score": score, "evaluation": ev})

        investigation.tools_used = tools_used
        investigation.findings = {
            "viable_matches": len(decisions),
            "still_ambiguous": still_ambiguous,
            "replan_count": replan_count,
            "top_score": viable_evals[0]["overall_score"] if viable_evals else (sorted_evals[0]["overall_score"] if sorted_evals else 0.0),
        }

        if not decisions:
            investigation.current_stage = "COMPLETED"
            investigation.status = "completed"
            investigation.termination_reason = "No candidates exceeded minimum hybrid match threshold."
            self.log_decision(
                investigation_id=investigation.id,
                user_id=target["user_id"],
                stage="COMPLETE",
                subject_type=f"{direction}_item",
                subject_id=target["id"],
                decision="no_viable_matches",
                reasoning=f"Evaluated {len(candidates)} candidate(s) across {len(tools_used)} tool step(s); none exceeded {settings.match_min_score:.2f}.",
            )
        else:
            investigation.current_stage = "VERIFY" if any(d["tier"] == "auto_verify" for d in decisions) else "COMPLETED"
            investigation.status = "awaiting_verification" if investigation.current_stage == "VERIFY" else "completed"
            investigation.termination_reason = (
                f"Identified {len(decisions)} viable match candidate(s)"
                + (" (ambiguous cluster held for review)." if still_ambiguous else ".")
            )

        self.db.commit()
        return {
            "decisions": decisions,
            "ambiguous_candidates": still_ambiguous,
            "replan_count": replan_count,
        }
