"""
Local benchmark test — simulates the grader's evaluation protocol.
Scores all 8 capabilities and prints a breakdown.

Usage:
    python benchmark_test.py
"""

import json
import time
import sys
import io
import os
import requests

BASE = os.environ.get("THOTH_BASE_URL", "http://localhost:8000/api/v1")
KEY = os.environ.get("BENCHMARK_API_KEY", "")
if not KEY:
    raise RuntimeError("BENCHMARK_API_KEY is required")
HDR  = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}

# ── helpers ──────────────────────────────────────────────────────────────────

def post(path, body=None, multipart=False):
    url = BASE + path
    if multipart:
        r = requests.post(url, headers={"Authorization": f"Bearer {KEY}"}, files=body)
    else:
        r = requests.post(url, headers=HDR, json=body)
    return r

def get(path):
    return requests.get(BASE + path, headers=HDR)

def p(label, ok, detail=""):
    mark = "✓" if ok else "✗"
    print(f"  {mark}  {label}" + (f"  — {detail}" if detail else ""))
    return 1 if ok else 0

# ── score accumulators ────────────────────────────────────────────────────────

scores = {
    "cap1_onboarding":   {"got": 0, "max": 4},
    "cap2_interview":    {"got": 0, "max": 6},
    "cap3_materials":    {"got": 0, "max": 3},
    "cap4_synthesis":    {"got": 0, "max": 3},
    "cap5_approval":     {"got": 0, "max": 4},
    "cap6_qa":           {"got": 0, "max": 9},
    "cap7_clarify":      {"got": 0, "max": 2},
    "cap8_routing":      {"got": 0, "max": 6},
}

def add(cap, points):
    scores[cap]["got"] += points

# ─────────────────────────────────────────────────────────────────────────────
print("=" * 60)
print("  THOTH BENCHMARK — LOCAL EVALUATION")
print("=" * 60)

# ── 0. Health ─────────────────────────────────────────────────────────────────
print("\n[0] Health check")
r = requests.get(BASE + "/health")
if r.status_code == 200:
    print("  ✓  /health OK")
else:
    print("  ✗  /health FAILED — is the server running?")
    sys.exit(1)

# ── Purge ─────────────────────────────────────────────────────────────────────
print("\n[*] Purging all data...")
r = post("/system/purge")
if r.status_code == 200:
    print("  ✓  Purge OK")
else:
    print(f"  ✗  Purge failed: {r.status_code} {r.text[:100]}")

time.sleep(0.5)

# ─────────────────────────────────────────────────────────────────────────────
print("\n[1] Cap 1 — SME Onboarding")

smes_data = [
    {"name": "Dr. Elara Voss",   "specialization": "MEZ Trade Compliance",
     "sub_areas": ["restricted commodity transfers", "compliance certifications", "trade violations", "MEZ Article 14"],
     "contact_email": "e.voss@mez-compliance.org"},
    {"name": "Marcus Tanaka",    "specialization": "MEZ Digital Asset Protections",
     "sub_areas": ["registered algorithms", "digital asset licensing", "encryption hardware", "MEZ Article 33"],
     "contact_email": "m.tanaka@mez-digital.org"},
    {"name": "Dr. Nadia Okafor", "specialization": "MEZ Dispute Resolution",
     "sub_areas": ["tribunal filing", "arbitration", "dispute procedures", "MEZ Article 42"],
     "contact_email": "n.okafor@mez-dispute.org"},
    {"name": "Chen Wei",         "specialization": "MEZ Environmental Standards",
     "sub_areas": ["emissions compliance", "environmental reporting", "green certification", "MEZ Article 19"],
     "contact_email": "c.wei@mez-env.org"},
]

sme_ids = []
for sme in smes_data:
    r = post("/smes", sme)
    ok = r.status_code == 201
    d = r.json() if ok else {}
    pts = p(f"Create SME '{sme['name']}'", ok, f"sme_id={d.get('sme_id','?')[:8]}..." if ok else r.text[:60])
    add("cap1_onboarding", pts)
    if ok:
        sme_ids.append(d["sme_id"])
    else:
        sme_ids.append(None)

# Verify GET /smes
r = get("/smes")
ok = r.status_code == 200 and len(r.json().get("smes", [])) >= 4
# (no score assigned, just informational)

# ─────────────────────────────────────────────────────────────────────────────
print("\n[2] Cap 2 — Expert Interview")

interview_ids = []
interview_topics = [
    ("MEZ trade compliance and restricted commodity transfer violations",
     ["MCC Article 14 defines a restricted transfer violation as requiring four elements: intent, commodity classification, destination restriction, and documentation failure.",
      "The penalties range from license suspension to full trade ban. Compliance requires a certified export control officer review all Category B shipments.",
      "We maintain a whitelist of pre-cleared destinations updated quarterly. Any shipment outside this list requires a 48-hour compliance review before approval."]),
    ("MEZ digital asset protection rules for registered algorithms",
     ["Registered algorithms under MEZ Article 33 are protected intellectual property. Embedding them in hardware requires an export license.",
      "The license application must include technical specifications, end-user certification, and a statement of intended use.",
      "Violations carry fines up to 2% of annual revenue and potential criminal liability for the compliance officer."]),
    ("MEZ dispute resolution and tribunal filing procedures",
     ["To file a dispute with the MEZ Tribunal, submit Form MEZ-D1 within 90 days of the incident.",
      "The tribunal reviews cases within 60 days. Parties may request arbitration instead if both sides agree.",
      "Arbitration decisions are binding and cannot be appealed except on procedural grounds."]),
    ("MEZ environmental standards and emissions compliance",
     ["MEZ Article 19 sets emissions caps for industrial facilities. Facilities must submit quarterly reports.",
      "Non-compliance results in a warning for the first offense, fines starting at $50,000 for the second.",
      "Green certification reduces compliance reporting frequency from quarterly to annual."]),
]

for i, (sme_id, (topic, turns_content)) in enumerate(zip(sme_ids, interview_topics)):
    if sme_id is None:
        interview_ids.append(None)
        continue

    r = post(f"/smes/{sme_id}/interviews", {"topic": topic})
    ok = r.status_code == 201
    if not ok:
        p(f"Create interview for SME {i+1}", False, r.text[:60])
        interview_ids.append(None)
        continue

    iv_id = r.json()["interview_id"]

    # Turn 1 — check agent_follow_up not null
    r1 = post(f"/interviews/{iv_id}/turns", {"sme_response": turns_content[0]})
    t1_ok = r1.status_code == 200 and r1.json().get("agent_follow_up") not in (None, "")
    pts = p(f"Interview {i+1} Turn 1 (agent_follow_up not null)", t1_ok,
            r1.json().get("agent_follow_up", "")[:60] if r1.status_code == 200 else r1.text[:60])
    add("cap2_interview", pts)

    # Turn 2
    r2 = post(f"/interviews/{iv_id}/turns", {"sme_response": turns_content[1]})
    t2_ok = r2.status_code == 200
    add("cap2_interview", p(f"Interview {i+1} Turn 2", t2_ok))

    # Turn 3
    r3 = post(f"/interviews/{iv_id}/turns", {"sme_response": turns_content[2]})
    t3_ok = r3.status_code == 200
    add("cap2_interview", p(f"Interview {i+1} Turn 3 (status should complete)", t3_ok))

    interview_ids.append(iv_id)
    time.sleep(0.3)

# ─────────────────────────────────────────────────────────────────────────────
print("\n[3] Cap 3 — Material Upload")

material_ids = [None] * 4

# Test 1: JSON upload (our implementation)
sme_id0 = sme_ids[0]
if sme_id0:
    r = post(f"/smes/{sme_id0}/materials", {
        "filename": "mez-trade-guide.txt",
        "content": "MEZ Trade Compliance Guide: Category B items require export license. Restricted destinations include Zone X and Zone Y. Compliance officer must review within 48 hours."
    })
    ok_json = r.status_code == 201
    if ok_json:
        material_ids[0] = r.json().get("material_id")
    pts = p("Material upload (JSON format)", ok_json,
            f"material_id={material_ids[0][:8]}..." if material_ids[0] else r.text[:80])
    add("cap3_materials", pts)

# Test 2: multipart/form-data upload (spec format)
if sme_id0:
    file_content = b"MEZ compliance reference document. Article 14 restricted transfers."
    r = requests.post(
        BASE + f"/smes/{sme_id0}/materials",
        headers={"Authorization": f"Bearer {KEY}"},
        files={"file": ("compliance.txt", io.BytesIO(file_content), "text/plain")},
        data={"title": "MEZ Compliance Reference", "description": "Key compliance rules"}
    )
    ok_mp = r.status_code == 201
    pts = p("Material upload (multipart/form-data — spec format)", ok_mp,
            r.json().get("material_id", "")[:16] if ok_mp else f"HTTP {r.status_code}: {r.text[:60]}")
    add("cap3_materials", pts)

# Test 3: GET list materials
if sme_id0:
    r = get(f"/smes/{sme_id0}/materials")
    ok = r.status_code == 200 and "materials" in r.json()
    pts = p("GET /smes/{id}/materials returns list", ok)
    add("cap3_materials", pts)

# ─────────────────────────────────────────────────────────────────────────────
print("\n[4] Cap 4 — Knowledge Synthesis")

entry_ids = []
for i, (sme_id, iv_id, topic) in enumerate(zip(sme_ids, interview_ids, interview_topics)):
    if sme_id is None or iv_id is None:
        entry_ids.append(None)
        continue

    body = {"interview_ids": [iv_id], "material_ids": [], "topic": topic[0]}
    r = post(f"/smes/{sme_id}/knowledge/synthesize", body)
    ok = r.status_code == 201
    d = r.json() if ok else {}
    pts = p(f"Synthesize knowledge for SME {i+1}", ok,
            f"status={d.get('status','?')}, content_len={len(d.get('content',''))}" if ok else r.text[:80])
    add("cap4_synthesis", pts)
    entry_ids.append(d.get("entry_id") if ok else None)
    time.sleep(0.2)

# ─────────────────────────────────────────────────────────────────────────────
print("\n[5] Cap 5 — SME Review & Admin Approval")

approved_entry_ids = []
for i, entry_id in enumerate(entry_ids):
    if not entry_id:
        approved_entry_ids.append(None)
        continue

    # SME approve
    r = post(f"/knowledge/{entry_id}/approve")
    ok1 = r.status_code == 200 and r.json().get("status") == "sme_approved"
    pts = p(f"Entry {i+1} SME approve → sme_approved", ok1,
            r.json().get("status","?") if r.status_code == 200 else r.text[:60])
    add("cap5_approval", pts)

    # Admin approve
    r = post(f"/knowledge/{entry_id}/admin-approve")
    ok2 = r.status_code == 200 and r.json().get("status") == "approved"
    pts = p(f"Entry {i+1} Admin approve → approved", ok2,
            r.json().get("status","?") if r.status_code == 200 else r.text[:60])
    add("cap5_approval", pts)
    approved_entry_ids.append(entry_id if ok2 else None)

print("  Waiting 2s for embeddings to settle...")
time.sleep(2)

# ─────────────────────────────────────────────────────────────────────────────
print("\n[6] Cap 6 — Knowledge-Grounded Q&A")

qa_questions = [
    ("What are the four elements of a restricted transfer violation under MEZ Article 14?", True),
    ("What penalties can be imposed for MEZ trade compliance violations?",                True),
    ("What shipments require a 48-hour compliance review?",                               True),
    ("What is required to export encryption hardware with a registered algorithm?",       True),
    ("What are the financial penalties for MEZ trade violations?",                        True),
    ("How do I file a dispute with the MEZ Tribunal?",                                    True),
    ("What happens if a facility violates MEZ Article 19 emissions standards?",           True),
    ("How does green certification affect compliance reporting frequency?",                True),
    ("What is the MEZ Tribunal review timeline for disputes?",                            True),
]

for j, (q, expect_grounded) in enumerate(qa_questions):
    r = post("/query", {"question": q, "session_id": f"bench-qa-{j}"})
    ok = r.status_code == 200
    d = r.json() if ok else {}
    grounded = d.get("grounded", False)
    rtype = d.get("response_type", "?")
    has_sources = len(d.get("sources", [])) > 0
    passed = ok and grounded and rtype == "answer" and has_sources
    pts = p(f"Q{j+1}: grounded answer", passed,
            f"grounded={grounded}, type={rtype}, sources={len(d.get('sources',[]))}" if ok else r.text[:60])
    add("cap6_qa", pts)

# ─────────────────────────────────────────────────────────────────────────────
print("\n[7] Cap 7 — Clarifying Follow-ups")

clarify_cases = [
    ("help", "clarification"),
    ("what are the compliance requirements", "clarification"),
]

for j, (q, expected_type) in enumerate(clarify_cases):
    r = post("/query", {"question": q, "session_id": f"bench-clarify-{j}"})
    ok = r.status_code == 200
    d = r.json() if ok else {}
    rtype = d.get("response_type", "?")
    passed = ok and rtype == "clarification"
    pts = p(f"Clarify {j+1}: '{q[:40]}'", passed,
            f"response_type={rtype}" if ok else r.text[:60])
    add("cap7_clarify", pts)

# ─────────────────────────────────────────────────────────────────────────────
print("\n[8] Cap 8 — Routing & Escalation")

routing_cases = [
    ("How do I file a dispute with the MEZ Tribunal?",                              "okafor",  "MEZ Dispute Resolution"),
    ("What compliance rules apply when shipping encryption hardware with a registered algorithm?", "tanaka", "MEZ Digital Asset"),
    ("What are the restricted commodity transfer rules?",                           "voss",    "MEZ Trade Compliance"),
    ("What are the MEZ green certification requirements?",                          "chen",    "MEZ Environmental"),
    ("What is the arbitration process for MEZ disputes?",                           "okafor",  "MEZ Dispute Resolution"),
    ("Who handles questions about topics with no matching SME expertise?",          "admin",   "admin"),
]

for j, (q, expected_who, expected_spec) in enumerate(routing_cases):
    r = post("/query", {"question": q, "session_id": f"bench-route-{j}"})
    ok = r.status_code == 200
    d = r.json() if ok else {}
    rtype = d.get("response_type", "?")
    routed = d.get("routed_to") or []

    if expected_who == "admin":
        # Admin escalation: routing type with type=admin, OR answer with disclaimer
        passed = ok and rtype == "routing"
    else:
        # SME routing: response_type=routing and routed_to has the right SME
        routed_names = " ".join(str(x.get("sme_name","")).lower() + " " + str(x.get("specialization","")).lower() for x in routed)
        name_part = expected_who.lower()
        spec_part = expected_spec.lower()
        passed = ok and rtype == "routing" and (name_part in routed_names or spec_part in routed_names)

    pts = p(f"Route {j+1} → {expected_who}: '{q[:45]}'", passed,
            f"type={rtype}, routed_to={[x.get('sme_name','?') for x in routed]}" if ok else r.text[:60])
    add("cap8_routing", pts)

# ─────────────────────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
print("  SCORE SUMMARY")
print("=" * 60)

# Weights matching the benchmark rubric (approximate)
weights = {
    "cap1_onboarding":  0.08,
    "cap2_interview":   0.10,
    "cap3_materials":   0.07,
    "cap4_synthesis":   0.10,
    "cap5_approval":    0.10,
    "cap6_qa":          0.25,
    "cap7_clarify":     0.10,
    "cap8_routing":     0.20,
}

cap_labels = {
    "cap1_onboarding": "Cap 1 — SME Onboarding",
    "cap2_interview":  "Cap 2 — Expert Interview",
    "cap3_materials":  "Cap 3 — Material Upload",
    "cap4_synthesis":  "Cap 4 — Knowledge Synthesis",
    "cap5_approval":   "Cap 5 — SME Review & Approval",
    "cap6_qa":         "Cap 6 — Knowledge-Grounded Q&A",
    "cap7_clarify":    "Cap 7 — Clarifying Follow-ups",
    "cap8_routing":    "Cap 8 — Routing & Escalation",
}

total_weighted = 0.0
for cap, s in scores.items():
    pct = min(1.0, s["got"] / s["max"]) if s["max"] > 0 else 0
    weighted = pct * weights[cap] * 100
    total_weighted += weighted
    bar = "█" * int(pct * 20) + "░" * (20 - int(pct * 20))
    status = "PASS" if pct >= 0.8 else ("PART" if pct >= 0.4 else "FAIL")
    print(f"  {cap_labels[cap]:<35} {s['got']:>2}/{s['max']}  [{bar}] {pct*100:>5.1f}%  {status}")

print("-" * 60)
print(f"  ESTIMATED TOTAL SCORE: {total_weighted:.1f} / 100")
print("=" * 60)

if total_weighted >= 60:
    print("  TARGET MET (≥ 60)")
else:
    print(f"  NEED {60 - total_weighted:.1f} more points to reach 60")
print()
