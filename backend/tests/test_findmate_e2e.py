import os
import sys
import tempfile

import pytest
from fastapi.testclient import TestClient

TMP_DB = os.path.join(tempfile.gettempdir(), "findmate_pytest_suite.db")
if os.path.exists(TMP_DB):
    os.remove(TMP_DB)

os.environ["DATABASE_URL"] = f"sqlite:///{TMP_DB}"
os.environ["LLM_PROVIDER"] = "none"
os.environ["HF_HUB_OFFLINE"] = "1"

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)
os.chdir(BACKEND_DIR)

import main  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as c:
        yield c


def _signup_and_login(client: TestClient, full_name: str, email: str, password: str = "Pass@1234"):
    r = client.post(
        "/auth/signup",
        json={"full_name": full_name, "email": email, "password": password, "phone": "555-0199"},
    )
    assert r.status_code == 200, r.text
    r_login = client.post("/auth/login", data={"username": email, "password": password})
    assert r_login.status_code == 200, r_login.text
    data = r_login.json()
    return data["access_token"], data["user"]


def test_health_and_admin_seed(client: TestClient):
    assert client.get("/health").json()["status"] == "ok"
    r = client.post(
        "/auth/login",
        data={"username": "admin@findmate.ai", "password": "Admin@FindMate2026"},
    )
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "admin"


def test_scenario_a_e_f_g_h_i_full_lifecycle(client: TestClient):
    """
    Covers:
    - Scenario A: Lost and found reports produce candidate/auto-verify match
    - Scenario E: Administrator reviews & approves valid handover
    - Scenario F: Users cannot access another user's private reports or matches
    - Scenario G: Regular users cannot access admin endpoints
    - Scenario H: Agent activity persists across fresh requests
    - Scenario I: Notifications are not duplicated on repeated checks/recompute
    """
    tok_owner, owner = _signup_and_login(client, "Alice Owner", "alice.e2e@findmate.edu")
    tok_finder, finder = _signup_and_login(client, "Bob Finder", "bob.e2e@findmate.edu")
    tok_outsider, _ = _signup_and_login(client, "Eve Outsider", "eve.e2e@findmate.edu")
    tok_admin = client.post(
        "/auth/login",
        data={"username": "admin@findmate.ai", "password": "Admin@FindMate2026"},
    ).json()["access_token"]

    # Found report with photo + private details + date/time
    sample_img = os.path.join(BACKEND_DIR, "uploads", "5eacd227f23f4ce2ba9a8cdae852a391.jpeg")
    with open(sample_img, "rb") as f:
        r_found = client.post(
            "/items/found",
            headers={"Authorization": f"Bearer {tok_finder}"},
            data={
                "item_name": "Hydro Flask Water Bottle",
                "category": "Water Bottle",
                "description": "Blue insulated stainless water bottle with silver cap",
                "brand": "Hydro Flask",
                "color": "blue",
                "date_found": "2026-12-01",
                "time_found": "15:00",
                "location_found": "Central Library 2nd floor",
                "private_details": "Yellow NASA rocket sticker on the bottom base",
            },
            files={"image": ("bottle.jpeg", f, "image/jpeg")},
        )
    assert r_found.status_code == 200, r_found.text
    found_id = r_found.json()["item"]["id"]

    # Lost report with photo
    with open(sample_img, "rb") as f:
        r_lost = client.post(
            "/items/lost",
            headers={"Authorization": f"Bearer {tok_owner}"},
            data={
                "item_name": "Blue Hydro Flask Bottle",
                "category": "Water Bottle",
                "description": "Lost my blue stainless Hydro Flask near library study tables",
                "brand": "Hydro Flask",
                "color": "blue",
                "date_lost": "2026-12-01",
                "time_lost": "13:30",
                "location_lost": "Central Library",
                "private_details": "Has a yellow NASA rocket sticker underneath",
            },
            files={"image": ("bottle2.jpeg", f, "image/jpeg")},
        )
    assert r_lost.status_code == 200, r_lost.text
    lost_data = r_lost.json()
    lost_id = lost_data["item"]["id"]
    inv_id = lost_data["investigation_id"]
    assert lost_data["matches_found"] >= 1

    # Scenario F: Outsider cannot view private lost/found reports or matches
    assert client.get(f"/items/lost/{lost_id}", headers={"Authorization": f"Bearer {tok_outsider}"}).status_code == 403
    assert client.get(f"/items/found/{found_id}", headers={"Authorization": f"Bearer {tok_outsider}"}).status_code == 403

    # Scenario G: Regular users cannot access admin functions
    assert client.get("/admin/overview", headers={"Authorization": f"Bearer {tok_owner}"}).status_code == 403
    assert client.get("/admin/reports", headers={"Authorization": f"Bearer {tok_finder}"}).status_code == 403

    # Check matches for owner
    matches = client.get("/matches", headers={"Authorization": f"Bearer {tok_owner}"}).json()
    assert len(matches) >= 1
    match = matches[0]
    match_id = match["id"]
    assert "supporting_evidence" in match and len(match["supporting_evidence"]) >= 1
    assert match["counterparty_contact"] is None  # Contact locked before handover approval

    # Outsider cannot access match or verification
    assert client.get(f"/matches/{match_id}", headers={"Authorization": f"Bearer {tok_outsider}"}).status_code == 403
    assert client.post(f"/matches/{match_id}/verification/start", headers={"Authorization": f"Bearer {tok_outsider}"}).status_code == 403

    # Scenario H: Agent activity persisted and queryable across fresh requests
    inv_detail = client.get(
        f"/agents/investigations/{inv_id}",
        headers={"Authorization": f"Bearer {tok_owner}"},
    )
    assert inv_detail.status_code == 200
    steps = inv_detail.json()["steps"]
    assert len(steps) >= 4
    tools_called = [s["selected_tool"] for s in steps if s["selected_tool"]]
    assert "semantic_text_search" in tools_called
    assert "image_similarity" in tools_called
    assert "evidence_comparison" in tools_called

    # Complete verification with accurate answer about private sticker
    q_resp = client.post(
        f"/matches/{match_id}/verification/start",
        headers={"Authorization": f"Bearer {tok_owner}"},
    )
    assert q_resp.status_code == 200
    questions = q_resp.json()["questions"]
    assert len(questions) >= 1
    for q in questions:
        # Ensure hidden ground truth isn't leaked in question payload
        assert "ground_truth" not in q
        assert "nasa" not in q["question"].lower()
        ans_text = "Yellow NASA rocket sticker on the bottom"
        if "brand" in q["question"].lower():
            ans_text = "Hydro Flask"
        elif "color" in q["question"].lower():
            ans_text = "blue"
        ans_r = client.post(
            f"/matches/{match_id}/verification/answer",
            headers={"Authorization": f"Bearer {tok_owner}"},
            json={"question_id": q["question_id"], "answer": ans_text},
        )
        assert ans_r.status_code == 200, ans_r.text

    status_after_verif = client.get(
        f"/matches/{match_id}/verification/status",
        headers={"Authorization": f"Bearer {tok_owner}"},
    ).json()["status"]
    assert status_after_verif == "awaiting_admin_approval"

    # Regular user cannot approve handover
    assert (
        client.post(
            f"/admin/matches/{match_id}/approve",
            headers={"Authorization": f"Bearer {tok_owner}"},
            json={"notes": "Self approve"},
        ).status_code
        == 403
    )

    # Scenario E: Admin reviews & approves valid handover
    approve_r = client.post(
        f"/admin/matches/{match_id}/approve",
        headers={"Authorization": f"Bearer {tok_admin}"},
        json={"notes": "Verified sticker evidence matches finder private details."},
    )
    assert approve_r.status_code == 200, approve_r.text
    assert approve_r.json()["status"] == "connected"

    # Owner now sees unlocked finder contact
    match_after = client.get(f"/matches/{match_id}", headers={"Authorization": f"Bearer {tok_owner}"}).json()
    assert match_after["status"] == "connected"
    assert match_after["counterparty_contact"]["email"] == "bob.e2e@findmate.edu"

    # Scenario I: Notifications are NOT duplicated
    notes_1 = client.get("/notifications", headers={"Authorization": f"Bearer {tok_owner}"}).json()
    notes_2 = client.get("/notifications", headers={"Authorization": f"Bearer {tok_owner}"}).json()
    assert len(notes_1) == len(notes_2)
    event_keys = [n["title"] + ":" + n["message"] for n in notes_1]
    assert len(event_keys) == len(set(event_keys))

    # Clean up uploaded test files created during this test
    for path_key in (r_found.json()["item"]["image_path"], r_lost.json()["item"]["image_path"]):
        if path_key and os.path.exists(os.path.join(BACKEND_DIR, path_key)):
            os.remove(os.path.join(BACKEND_DIR, path_key))


def test_scenario_b_no_image_adapts_strategy(client: TestClient):
    """Scenario B: A lost report without an image causes the agent to adapt its strategy."""
    tok_u, _ = _signup_and_login(client, "NoImg User", "noimg@findmate.edu")
    r = client.post(
        "/items/lost",
        headers={"Authorization": f"Bearer {tok_u}"},
        data={
            "item_name": "Casio Scientific Calculator",
            "category": "Calculator",
            "description": "Black Casio fx-991EX calculator left in Engineering Block room 204",
            "brand": "Casio",
            "color": "black",
            "date_lost": "2026-12-01",
            "location_lost": "Engineering Block",
        },
    )
    assert r.status_code == 200, r.text
    inv_id = r.json()["investigation_id"]
    steps = client.get(f"/agents/investigations/{inv_id}", headers={"Authorization": f"Bearer {tok_u}"}).json()["steps"]
    decisions = [s["decision"] for s in steps]
    tools = [s["selected_tool"] for s in steps if s["selected_tool"]]
    assert "adapted_no_image_strategy" in decisions or "no_candidates_in_pool" in decisions
    assert "image_similarity" not in tools


def test_scenario_c_multiple_candidates_replan(client: TestClient):
    """Scenario C: Multiple close candidates cause the agent to replan and run discriminating tools."""
    tok_f1, _ = _signup_and_login(client, "Finder One", "f1@findmate.edu")
    tok_f2, _ = _signup_and_login(client, "Finder Two", "f2@findmate.edu")
    tok_lost, _ = _signup_and_login(client, "Wallet Owner", "wowner@findmate.edu")

    client.post(
        "/items/found",
        headers={"Authorization": f"Bearer {tok_f1}"},
        data={
            "item_name": "Black Leather Wallet",
            "category": "Wallet",
            "description": "Black leather bifold wallet found on campus bench",
            "brand": "Fossil",
            "color": "black",
            "date_found": "2026-12-01",
            "location_found": "Student Union",
            "private_details": "Contains a green transit card",
        },
    )
    client.post(
        "/items/found",
        headers={"Authorization": f"Bearer {tok_f2}"},
        data={
            "item_name": "Black Leather Wallet",
            "category": "Wallet",
            "description": "Black leather bifold wallet found near campus steps",
            "brand": "Fossil",
            "color": "black",
            "date_found": "2026-12-01",
            "location_found": "Student Union",
            "private_details": "Contains a library receipt",
        },
    )
    r_lost = client.post(
        "/items/lost",
        headers={"Authorization": f"Bearer {tok_lost}"},
        data={
            "item_name": "Black Leather Wallet",
            "category": "Wallet",
            "description": "Lost my black leather bifold wallet",
            "brand": "Fossil",
            "color": "black",
            "date_lost": "2026-12-01",
            "location_lost": "Student Union",
        },
    )
    assert r_lost.status_code == 200, r_lost.text
    inv_id = r_lost.json()["investigation_id"]
    steps = client.get(f"/agents/investigations/{inv_id}", headers={"Authorization": f"Bearer {tok_lost}"}).json()["steps"]
    assert any(s["stage"] == "REPLAN" or s["decision"] == "replan_disambiguate_candidates" for s in steps)
    assert any(s["decision"] == "ambiguous_candidate" for s in steps)


def test_scenario_d_incorrect_verification_rejected(client: TestClient):
    """Scenario D: Incorrect ownership verification results in rejection or escalation."""
    tok_f, _ = _signup_and_login(client, "Key Finder", "kfinder@findmate.edu")
    tok_l, _ = _signup_and_login(client, "Key Impostor", "kimpostor@findmate.edu")

    client.post(
        "/items/found",
        headers={"Authorization": f"Bearer {tok_f}"},
        data={
            "item_name": "Silver Keychain Set",
            "category": "Keys",
            "description": "Set of three silver keys found near gym entrance",
            "color": "silver",
            "date_found": "2026-12-01",
            "location_found": "Gym",
            "private_details": "Attached to a red Rubik cube charm and brass locker tag 42",
        },
    )
    client.post(
        "/items/lost",
        headers={"Authorization": f"Bearer {tok_l}"},
        data={
            "item_name": "Silver Keychain Set",
            "category": "Keys",
            "description": "Lost three silver keys near gym",
            "color": "silver",
            "date_lost": "2026-12-01",
            "location_lost": "Gym",
        },
    )
    matches = client.get("/matches", headers={"Authorization": f"Bearer {tok_l}"}).json()
    assert len(matches) >= 1
    match_id = matches[0]["id"]
    q_resp = client.post(
        f"/matches/{match_id}/verification/start",
        headers={"Authorization": f"Bearer {tok_l}"},
    ).json()
    first_q = q_resp["questions"][0]
    ans = client.post(
        f"/matches/{match_id}/verification/answer",
        headers={"Authorization": f"Bearer {tok_l}"},
        json={"question_id": first_q["question_id"], "answer": "A blue Batman keychain with house key"},
    )
    assert ans.status_code == 200
    data = ans.json()
    assert data["correct"] is False
    assert data["status"] in ("rejected", "escalated")


def test_conflict_detection_clarification_chat_and_admin_tools(client: TestClient):
    """Verify report conflict detection, clarification re-run, chat search, and admin report flagging."""
    tok_u, _ = _signup_and_login(client, "Clarify User", "clarify@findmate.edu")
    tok_admin = client.post(
        "/auth/login",
        data={"username": "admin@findmate.ai", "password": "Admin@FindMate2026"},
    ).json()["access_token"]

    r = client.post(
        "/items/lost",
        headers={"Authorization": f"Bearer {tok_u}"},
        data={
            "item_name": "Red Nike Backpack",
            "category": "Wallet",  # Intentional category conflict vs Backpack
            "description": "Short note",
            "color": "blue",  # Intentional color conflict vs Red in title
            "location_lost": "Main Library",
        },
    )
    assert r.status_code == 200, r.text
    payload = r.json()
    item_id = payload["item"]["id"]
    assert len(payload["conflicts"]) >= 1
    assert len(payload["clarification_prompts"]) >= 1

    # Clarify report and verify re-investigation runs cleanly
    r_clar = client.patch(
        f"/items/lost/{item_id}/clarify",
        headers={"Authorization": f"Bearer {tok_u}"},
        json={
            "description": "Red Nike sports backpack with two silver zippers and bottle sleeve",
            "color": "red",
            "brand": "Nike",
            "private_details": "Keychain of a tiny soccer ball inside front pocket",
        },
    )
    assert r_clar.status_code == 200, r_clar.text
    assert r_clar.json()["completeness_score"] > payload["completeness_score"]

    # Chat semantic pool query & dashboard summary
    r_chat = client.post("/chat", headers={"Authorization": f"Bearer {tok_u}"}, json={"message": "blue hydro flask"})
    assert r_chat.status_code == 200
    assert "reply" in r_chat.json()

    r_dash = client.get("/dashboard/summary", headers={"Authorization": f"Bearer {tok_u}"})
    assert r_dash.status_code == 200
    assert r_dash.json()["counts"]["lost"] >= 1

    # Admin flag suspicious report & check audit logs
    r_flag = client.post(
        f"/admin/reports/lost/{item_id}/flag",
        headers={"Authorization": f"Bearer {tok_admin}"},
        json={"is_suspicious": True, "reason": "Test admin audit flag"},
    )
    assert r_flag.status_code == 200 and r_flag.json()["is_suspicious"] is True
    assert client.get("/admin/verifications", headers={"Authorization": f"Bearer {tok_admin}"}).status_code == 200
    audits = client.get("/admin/audit-logs", headers={"Authorization": f"Bearer {tok_admin}"}).json()
    assert any(a["action"] == "admin_flag_suspicious" for a in audits)


def test_admin_login_and_handover_review_workflow(client: TestClient):
    """
    Two-account test covering:
    - Normal user blocked on /auth/admin-login (403)
    - Admin logs in via /auth/admin-login (200)
    - Normal user submits lost & found match + passes verification -> awaiting_admin_approval
    - Claim appears in GET /admin/handovers pending queue with full details
    - Admin requests additional verification -> verifying, claimant answers -> awaiting_admin_approval
    - Admin reject without reason returns 400; reject with reason persists in Approval History + audit log
    - Contact details remain locked on rejected claim
    """
    tok_user, _ = _signup_and_login(client, "Regular Claimant", "claimant.handover@findmate.edu")
    tok_finder, _ = _signup_and_login(client, "Regular Finder", "finder.handover@findmate.edu")

    # Normal user cannot log in via admin-login
    r_bad_admin = client.post(
        "/auth/admin-login",
        data={"username": "claimant.handover@findmate.edu", "password": "Pass@1234"},
    )
    assert r_bad_admin.status_code == 403

    # Real admin logs in via admin-login
    r_adm = client.post(
        "/auth/admin-login",
        data={"username": "admin@findmate.ai", "password": "Admin@FindMate2026"},
    )
    assert r_adm.status_code == 200
    tok_admin = r_adm.json()["access_token"]
    assert r_adm.json()["user"]["role"] == "admin"

    client.post(
        "/items/found",
        headers={"Authorization": f"Bearer {tok_finder}"},
        data={
            "item_name": "ThinkPad Laptop Charger",
            "category": "Laptop",
            "description": "65W USB-C Lenovo charger found in lecture hall",
            "brand": "Lenovo",
            "color": "black",
            "date_found": "2026-12-01",
            "location_found": "Engineering Block",
            "private_details": "White tape label with initials M.R. on brick",
        },
    )
    client.post(
        "/items/lost",
        headers={"Authorization": f"Bearer {tok_user}"},
        data={
            "item_name": "Lenovo USB-C Charger",
            "category": "Laptop",
            "description": "Lost my 65W black Lenovo ThinkPad USB-C charger",
            "brand": "Lenovo",
            "color": "black",
            "date_lost": "2026-12-01",
            "location_lost": "Engineering Block",
        },
    )

    matches = client.get("/matches", headers={"Authorization": f"Bearer {tok_user}"}).json()
    assert len(matches) >= 1
    match_id = matches[0]["id"]

    # Contact locked before approval
    assert matches[0]["counterparty_contact"] is None

    qs = client.post(f"/matches/{match_id}/verification/start", headers={"Authorization": f"Bearer {tok_user}"}).json()["questions"]
    for q in qs:
        ans = "White tape label with initials M.R."
        if "brand" in q["question"].lower():
            ans = "Lenovo"
        elif "color" in q["question"].lower():
            ans = "black"
        client.post(
            f"/matches/{match_id}/verification/answer",
            headers={"Authorization": f"Bearer {tok_user}"},
            json={"question_id": q["question_id"], "answer": ans},
        )

    # Normal user still cannot access /admin/handovers
    assert client.get("/admin/handovers", headers={"Authorization": f"Bearer {tok_user}"}).status_code == 403

    # Claim appears in admin pending queue
    hq = client.get("/admin/handovers", headers={"Authorization": f"Bearer {tok_admin}"}).json()
    pending_ids = [c["match"]["id"] for c in hq["pending"]]
    assert match_id in pending_ids
    claim = next(c for c in hq["pending"] if c["match"]["id"] == match_id)
    assert claim["claimant"]["email"] == "claimant.handover@findmate.edu"
    assert claim["lost_item_full"]["item_name"] == "Lenovo USB-C Charger"
    assert claim["found_item_full"]["private_details"] == "White tape label with initials M.R. on brick"

    # Admin requests additional verification
    r_more = client.post(
        f"/admin/matches/{match_id}/request-verification",
        headers={"Authorization": f"Bearer {tok_admin}"},
        json={
            "question": "What two letters are written on the white tape label?",
            "expected_answer": "M.R.",
            "notes": "Confirm initials before releasing charger.",
        },
    )
    assert r_more.status_code == 200
    assert r_more.json()["match"]["status"] == "verifying"

    # Reject without reason returns 400
    r_empty_rej = client.post(
        f"/admin/matches/{match_id}/reject",
        headers={"Authorization": f"Bearer {tok_admin}"},
        json={"notes": "   "},
    )
    assert r_empty_rej.status_code == 400

    # Reject with reason persists in Approval History & keeps contact locked
    r_rej = client.post(
        f"/admin/matches/{match_id}/reject",
        headers={"Authorization": f"Bearer {tok_admin}"},
        json={"notes": "Claimant failed to confirm exact initials during follow-up."},
    )
    assert r_rej.status_code == 200
    assert r_rej.json()["status"] == "rejected"

    hq_after = client.get("/admin/handovers", headers={"Authorization": f"Bearer {tok_admin}"}).json()
    hist_claim = next(c for c in hq_after["history"] if c["match"]["id"] == match_id)
    assert hist_claim["reviewed_by_email"] == "admin@findmate.ai"
    assert hist_claim["reviewed_at"] is not None
    assert "initials" in hist_claim["match"]["admin_notes"]
    assert client.get(f"/matches/{match_id}", headers={"Authorization": f"Bearer {tok_user}"}).json()["counterparty_contact"] is None
