"""Quick smoke test for all 8 capabilities."""

import json
import os
import time
import urllib.request

BASE = "http://localhost:8000/api/v1"
API_KEY = os.environ.get("BENCHMARK_API_KEY", "")
if not API_KEY:
    raise RuntimeError("BENCHMARK_API_KEY is required")
HEADERS = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}


def req(method, path, body=None):
    data = json.dumps(body).encode() if body else None
    r = urllib.request.Request(f"{BASE}{path}", data=data, headers=HEADERS, method=method)
    try:
        res = urllib.request.urlopen(r)
        return res.status, json.loads(res.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"  [HTTP {e.code}] raw body: {repr(body[:300])}")
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"raw": body}
    except Exception as e:
        print(f"  [ERROR] {e}")
        return 0, {"error": str(e)}


def check(label, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}" + (f" — {detail}" if detail else ""))
    return condition


print("\n=== Thoth Smoke Test ===\n")

# Cap 1 — SME Onboarding
status, data = req("POST", "/smes", {
    "name": "Test Expert", "specialization": "Legal",
    "sub_areas": ["GDPR", "Contracts"], "contact_email": "test@example.com"
})
cap1 = check("Cap1 SME Onboarding", status == 201 and "sme_id" in data, f"status={status}")
sme_id = data.get("sme_id", "")

# Cap 3 — Material Upload
status, data = req("POST", f"/smes/{sme_id}/materials", {
    "filename": "gdpr.txt",
    "content": "Under GDPR Article 33, data breaches must be reported within 72 hours."
})
check("Cap3 Material Upload (POST)", status == 201 and "material_id" in data, f"status={status}")
material_id = data.get("material_id", "")

status, data = req("GET", f"/smes/{sme_id}/materials")
check("Cap3 Material List (GET)", status == 200, f"status={status}")

# Cap 2 — Expert Interview
status, data = req("POST", f"/smes/{sme_id}/interviews", {"topic": "GDPR data breach notification"})
check("Cap2 Create Interview", status == 201, f"status={status}")
interview_id = data.get("interview_id", "")

status, data = req("POST", f"/interviews/{interview_id}/turns", {
    "sme_response": "We notify authorities within 72 hours and document all incidents in detail."
})
follow_up = data.get("agent_follow_up")
check("Cap2 Turn 1 agent_follow_up not null", follow_up is not None, f"agent_follow_up={repr(follow_up)}")

# Cap 7 — Clarifying Follow-ups
status, data = req("POST", "/query", {"question": "help", "session_id": "smoke-clarify-1"})
check("Cap7 Short question → clarification", data.get("response_type") == "clarification", f"response_type={data.get('response_type')}")

status, data = req("POST", "/query", {"question": "what about it", "session_id": "smoke-clarify-2"})
check("Cap7 Ambiguous question → clarification", data.get("response_type") == "clarification", f"response_type={data.get('response_type')}")

# Cap 6 — Q&A (needs approved knowledge in DB)
status, data = req("POST", "/query", {
    "question": "What is the contract review process?",
    "session_id": "smoke-qa-1"
})
check("Cap6 Q&A response_type is answer", data.get("response_type") == "answer", f"response_type={data.get('response_type')}")
check("Cap6 Q&A grounded", data.get("grounded") is True, f"grounded={data.get('grounded')} (needs approved KB entries)")

# Cap 8 — Routing
status, data = req("POST", "/query", {
    "question": "What are the GDPR requirements for cross-border data transfers in contracts?",
    "session_id": "smoke-route-1"
})
rt = data.get("response_type")
check("Cap8 Routing or grounded answer", rt in ("routing", "answer"), f"response_type={rt}")

# Auth login
status, data = req("POST", "/auth/login", {"email": "sme@thoth.com", "password": "sme123"})
check("Auth SME login", status == 200 and data.get("role") == "sme", f"status={status} role={data.get('role')}")

status, data = req("POST", "/auth/login", {"email": "sme@thoth.com", "password": "wrong"})
check("Auth wrong password → 401", status == 401, f"status={status}")

print("\n=== Done ===")
print("Note: Cap4/5/6 grounded require completed interview + synthesize + approve flow.")
print("Run 'python seed_data.py' first if Cap6 grounded FAIL.")
