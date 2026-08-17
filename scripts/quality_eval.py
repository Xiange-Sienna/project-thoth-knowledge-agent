"""
LLM-judge quality evaluation for Thoth — knowledge synthesis + Q&A accuracy.

Evaluates two things that benchmark_test.py cannot (it only checks structure):
  1. Synthesis quality: does synthesized content faithfully cover interview facts?
  2. Q&A accuracy:     do answers contain correct, complete, grounded information?

Usage:
    python quality_eval.py              # use data already in system (run after benchmark_test.py)
    python quality_eval.py --setup      # purge + fresh pipeline + eval (standalone)

Judge model: claude-haiku-4.5 via OpenRouter (fast, cheap, consistent)
Scoring: each dimension 1–5, averaged per section and overall
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv
from openai import OpenAI

# ── env ───────────────────────────────────────────────────────────────────────
load_dotenv(Path(__file__).parent.parent / "backend" / ".env")

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
JUDGE_MODEL = "anthropic/claude-haiku-4.5"

BASE = os.environ.get("THOTH_BASE_URL", "http://localhost:8000/api/v1")
KEY = os.environ.get("BENCHMARK_API_KEY", "")
if not KEY:
    raise RuntimeError("BENCHMARK_API_KEY is required")
HDR  = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}

# ── ground truth: same knowledge seeded by benchmark_test.py ─────────────────

SMES_DATA = [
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

INTERVIEW_TOPICS = [
    ("MEZ trade compliance and restricted commodity transfer violations", [
        "MCC Article 14 defines a restricted transfer violation as requiring four elements: intent, commodity classification, destination restriction, and documentation failure.",
        "The penalties range from license suspension to full trade ban. Compliance requires a certified export control officer review all Category B shipments.",
        "We maintain a whitelist of pre-cleared destinations updated quarterly. Any shipment outside this list requires a 48-hour compliance review before approval.",
    ]),
    ("MEZ digital asset protection rules for registered algorithms", [
        "Registered algorithms under MEZ Article 33 are protected intellectual property. Embedding them in hardware requires an export license.",
        "The license application must include technical specifications, end-user certification, and a statement of intended use.",
        "Violations carry fines up to 2% of annual revenue and potential criminal liability for the compliance officer.",
    ]),
    ("MEZ dispute resolution and tribunal filing procedures", [
        "To file a dispute with the MEZ Tribunal, submit Form MEZ-D1 within 90 days of the incident.",
        "The tribunal reviews cases within 60 days. Parties may request arbitration instead if both sides agree.",
        "Arbitration decisions are binding and cannot be appealed except on procedural grounds.",
    ]),
    ("MEZ environmental standards and emissions compliance", [
        "MEZ Article 19 sets emissions caps for industrial facilities. Facilities must submit quarterly reports.",
        "Non-compliance results in a warning for the first offense, fines starting at $50,000 for the second.",
        "Green certification reduces compliance reporting frequency from quarterly to annual.",
    ]),
]

# Q&A evaluation cases: question + authoritative ground-truth facts
QA_EVAL_CASES = [
    {
        "question": "What are the four elements of a restricted transfer violation under MEZ Article 14?",
        "ground_truth": [
            "MCC Article 14 defines a restricted transfer violation requiring four elements: intent, commodity classification, destination restriction, and documentation failure.",
        ],
        "key_facts": ["intent", "commodity classification", "destination restriction", "documentation failure"],
    },
    {
        "question": "What penalties can be imposed for MEZ trade compliance violations?",
        "ground_truth": [
            "Penalties range from license suspension to full trade ban.",
        ],
        "key_facts": ["license suspension", "full trade ban"],
    },
    {
        "question": "What shipments require a 48-hour compliance review?",
        "ground_truth": [
            "Any shipment outside the pre-cleared destinations whitelist requires a 48-hour compliance review before approval.",
        ],
        "key_facts": ["outside the pre-cleared destinations whitelist", "48-hour compliance review"],
    },
    {
        "question": "What is required to export encryption hardware with a registered algorithm?",
        "ground_truth": [
            "Embedding registered algorithms in hardware requires an export license.",
            "License application must include technical specifications, end-user certification, and statement of intended use.",
        ],
        "key_facts": ["export license", "technical specifications", "end-user certification", "statement of intended use"],
    },
    {
        "question": "What are the financial penalties for MEZ digital asset violations?",
        "ground_truth": [
            "Violations carry fines up to 2% of annual revenue and potential criminal liability for the compliance officer.",
        ],
        "key_facts": ["2% of annual revenue", "criminal liability for the compliance officer"],
    },
    {
        "question": "How do I file a dispute with the MEZ Tribunal?",
        "ground_truth": [
            "Submit Form MEZ-D1 within 90 days of the incident.",
        ],
        "key_facts": ["Form MEZ-D1", "90 days"],
    },
    {
        "question": "What happens if a facility violates MEZ Article 19 emissions standards?",
        "ground_truth": [
            "Warning for first offense; fines starting at $50,000 for the second offense.",
        ],
        "key_facts": ["warning for first offense", "$50,000", "second offense"],
    },
    {
        "question": "How does green certification affect compliance reporting frequency?",
        "ground_truth": [
            "Green certification reduces compliance reporting frequency from quarterly to annual.",
        ],
        "key_facts": ["quarterly to annual", "annual"],
    },
    {
        "question": "What is the MEZ Tribunal review timeline for disputes?",
        "ground_truth": [
            "The tribunal reviews cases within 60 days.",
            "Parties may request arbitration if both sides agree; arbitration decisions are binding.",
        ],
        "key_facts": ["60 days", "arbitration if both sides agree", "binding"],
    },
]

# ── API helpers ───────────────────────────────────────────────────────────────

def api_post(path: str, body=None) -> requests.Response:
    return requests.post(BASE + path, headers=HDR, json=body)

def api_get(path: str) -> requests.Response:
    return requests.get(BASE + path, headers=HDR)

# ── LLM judge ─────────────────────────────────────────────────────────────────

_judge: OpenAI | None = None

def get_judge() -> OpenAI:
    global _judge
    if _judge is None:
        if not OPENROUTER_API_KEY:
            print("ERROR: OPENROUTER_API_KEY not set in backend/.env")
            sys.exit(1)
        _judge = OpenAI(api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL)
    return _judge


def _parse_json_from_llm(raw: str) -> dict:
    """Strip markdown fences then parse JSON."""
    text = raw.strip()
    if text.startswith("```"):
        parts = text.split("```")
        # parts[1] is the code block content, possibly starting with 'json\n'
        text = parts[1]
        if text.lower().startswith("json"):
            text = text[4:]
    return json.loads(text.strip())


def judge_qa(question: str, ground_truth: list[str], answer: str, sources: list) -> dict:
    """
    Score a Q&A response on 4 dimensions (1–5 each):
      factual_accuracy, completeness, faithfulness, clarity
    """
    gt_str = "\n".join(f"  • {f}" for f in ground_truth)
    src_str = ", ".join(str(s) for s in sources) if sources else "none cited"

    prompt = f"""You are an expert evaluator for a knowledge management Q&A system.

QUESTION:
{question}

AUTHORITATIVE GROUND-TRUTH FACTS:
{gt_str}

SYSTEM'S ANSWER:
{answer}

SOURCES CITED: {src_str}

Score the answer on each of these 4 dimensions from 1 (very poor) to 5 (excellent):

1. factual_accuracy — Are the specific facts correct and consistent with the ground truth?
   5 = all key facts present and accurate
   3 = mostly correct, one fact imprecise or missing
   1 = major factual errors or hallucinations

2. completeness — Does the answer address all aspects of the question?
   5 = fully answers everything asked
   3 = covers the main point, misses secondary details
   1 = only partially answers or misses the main point

3. faithfulness — Is the answer grounded in the cited sources with no unsupported claims?
   5 = entirely based on cited knowledge, nothing invented
   3 = mostly grounded, minor unsupported inference
   1 = fabricates details not derivable from sources

4. clarity — Is the answer clear, well-structured, and appropriately concise?
   5 = exceptionally clear and readable
   3 = understandable but could be clearer
   1 = confusing, verbose, or poorly written

Return ONLY a JSON object (no markdown, no explanation outside the JSON):
{{"factual_accuracy": <1-5>, "completeness": <1-5>, "faithfulness": <1-5>, "clarity": <1-5>, "feedback": "<one concise sentence>"}}"""

    try:
        resp = get_judge().chat.completions.create(
            model=JUDGE_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=250,
        )
        return _parse_json_from_llm(resp.choices[0].message.content or "")
    except Exception as exc:
        return {"factual_accuracy": 0, "completeness": 0, "faithfulness": 0, "clarity": 0,
                "feedback": f"Judge error: {exc}"}


def judge_synthesis(topic: str, interview_turns: list[str], synthesized_content: str) -> dict:
    """
    Score a synthesized knowledge entry on 3 dimensions (1–5 each):
      coverage, faithfulness, coherence
    """
    turns_str = "\n".join(f"  Turn {i+1}: {t}" for i, t in enumerate(interview_turns))

    prompt = f"""You are an expert evaluator for a knowledge management system.

SYNTHESIS TOPIC: {topic}

SOURCE INTERVIEW CONTENT (what the expert said, verbatim):
{turns_str}

SYNTHESIZED KNOWLEDGE ENTRY:
{synthesized_content}

Score the synthesis on each of these 3 dimensions from 1 (very poor) to 5 (excellent):

1. coverage — Does the synthesis capture all the key information from the interview?
   5 = all important facts and specific details (names, numbers, procedures) preserved
   3 = main points covered, some specific details lost
   1 = major information from the interview is missing

2. faithfulness — Does the synthesis avoid adding facts not present in the interview?
   5 = entirely based on interview content, nothing invented
   3 = mostly faithful, minor re-phrasing that slightly changes meaning
   1 = contains fabricated or unsupported claims

3. coherence — Is the synthesis well-organized, readable, and easy to reference?
   5 = well-structured, professional, ready-to-use knowledge article
   3 = readable but structure or flow could be improved
   1 = disorganized, repetitive, or reads as a raw dump

Return ONLY a JSON object (no markdown, no explanation outside the JSON):
{{"coverage": <1-5>, "faithfulness": <1-5>, "coherence": <1-5>, "feedback": "<one concise sentence>"}}"""

    try:
        resp = get_judge().chat.completions.create(
            model=JUDGE_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=200,
        )
        return _parse_json_from_llm(resp.choices[0].message.content or "")
    except Exception as exc:
        return {"coverage": 0, "faithfulness": 0, "coherence": 0, "feedback": f"Judge error: {exc}"}

# ── optional setup (mirrors benchmark_test.py, without scoring) ───────────────

def run_setup() -> dict[str, list[str]]:
    """
    Purge + full pipeline: SMEs → interviews → synthesis → approval.
    Returns mapping of topic → entry_id for the approved knowledge entries.
    """
    print("\n[SETUP] Purging existing data...")
    r = api_post("/system/purge")
    if r.status_code != 200:
        print(f"  WARNING: purge returned {r.status_code} — continuing anyway")

    time.sleep(0.5)

    print("[SETUP] Creating SMEs...")
    sme_ids: list[str | None] = []
    for sme in SMES_DATA:
        r = api_post("/smes", sme)
        if r.status_code == 201:
            sme_ids.append(r.json()["sme_id"])
            print(f"  + {sme['name']}")
        else:
            print(f"  FAILED: {sme['name']} — {r.text[:80]}")
            sme_ids.append(None)

    print("[SETUP] Running interviews...")
    interview_ids: list[str | None] = []
    for sme_id, (topic, turns) in zip(sme_ids, INTERVIEW_TOPICS):
        if sme_id is None:
            interview_ids.append(None)
            continue
        r = api_post(f"/smes/{sme_id}/interviews", {"topic": topic})
        if r.status_code != 201:
            interview_ids.append(None)
            continue
        iv_id = r.json()["interview_id"]
        for turn in turns:
            api_post(f"/interviews/{iv_id}/turns", {"sme_response": turn})
            time.sleep(0.1)
        interview_ids.append(iv_id)

    print("[SETUP] Synthesizing knowledge...")
    entry_ids: list[str | None] = []
    for sme_id, iv_id, (topic, _) in zip(sme_ids, interview_ids, INTERVIEW_TOPICS):
        if not sme_id or not iv_id:
            entry_ids.append(None)
            continue
        r = api_post(f"/smes/{sme_id}/knowledge/synthesize",
                     {"interview_ids": [iv_id], "material_ids": [], "topic": topic})
        if r.status_code == 201:
            entry_ids.append(r.json()["entry_id"])
        else:
            print(f"  FAILED synthesis: {r.text[:80]}")
            entry_ids.append(None)
        time.sleep(0.2)

    print("[SETUP] Approving entries...")
    for eid in entry_ids:
        if not eid:
            continue
        api_post(f"/knowledge/{eid}/approve")
        api_post(f"/knowledge/{eid}/admin-approve")

    print("[SETUP] Waiting for embeddings to settle...")
    time.sleep(2)

    # Return approved entry content indexed by topic
    topic_to_entry: dict[str, str] = {}
    for (topic, _), eid in zip(INTERVIEW_TOPICS, entry_ids):
        if eid:
            topic_to_entry[topic] = eid

    return topic_to_entry


def discover_existing_entries() -> dict[str, dict]:
    """
    GET /knowledge?status=approved and match entries to known topics.
    Returns {topic: entry_row}.
    """
    r = api_get("/knowledge?status=approved")
    if r.status_code != 200:
        print(f"  ERROR: GET /knowledge returned {r.status_code}")
        return {}
    entries = r.json().get("entries", [])
    topic_to_entry: dict[str, dict] = {}
    for entry in entries:
        etopic: str = entry.get("topic", "")
        # Match to known topics by substring
        for topic, _ in INTERVIEW_TOPICS:
            if etopic.lower() in topic.lower() or topic.lower() in etopic.lower():
                topic_to_entry[topic] = entry
                break
        else:
            topic_to_entry[etopic] = entry  # keep unknown entries too
    return topic_to_entry


# ── scoring helpers ───────────────────────────────────────────────────────────

def fmt_bar(score: float, max_score: float = 5.0, width: int = 20) -> str:
    frac = min(1.0, score / max_score)
    filled = int(frac * width)
    return "█" * filled + "░" * (width - filled)

def grade(avg: float) -> str:
    if avg >= 4.5: return "EXCELLENT"
    if avg >= 3.5: return "GOOD"
    if avg >= 2.5: return "FAIR"
    return "POOR"

# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="LLM-judge quality eval for Thoth")
    parser.add_argument("--setup", action="store_true",
                        help="Purge + fresh pipeline before evaluation")
    args = parser.parse_args()

    # Health check
    try:
        r = requests.get(BASE + "/health")
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
    except Exception as exc:
        print(f"ERROR: Server not responding at {BASE} — {exc}")
        sys.exit(1)

    print("=" * 65)
    print("  THOTH QUALITY EVALUATION  (LLM-as-judge)")
    print(f"  Judge model: {JUDGE_MODEL}")
    print("=" * 65)

    # ── Setup or discover ─────────────────────────────────────────────────────
    if args.setup:
        topic_to_entry_id = run_setup()
        # Re-fetch content for synthesis eval
        topic_to_entry: dict[str, dict] = {}
        for topic, eid in topic_to_entry_id.items():
            r2 = api_get(f"/knowledge/{eid}")
            if r2.status_code == 200:
                topic_to_entry[topic] = r2.json()
    else:
        print("\n[INFO] Using existing data (run with --setup to start fresh)")
        topic_to_entry = discover_existing_entries()
        if not topic_to_entry:
            print("ERROR: No approved knowledge entries found.")
            print("       Run benchmark_test.py first, or use --setup flag.")
            sys.exit(1)
        print(f"[INFO] Found {len(topic_to_entry)} approved knowledge entries")

    # ═══════════════════════════════════════════════════════════════════════════
    print("\n" + "═" * 65)
    print("  SECTION A — KNOWLEDGE SYNTHESIS QUALITY")
    print("  Dimensions: coverage · faithfulness · coherence  (each 1–5)")
    print("═" * 65)

    synth_results: list[dict] = []

    for topic, turns in INTERVIEW_TOPICS:
        entry = topic_to_entry.get(topic)
        if not entry:
            # Try partial match
            for k, v in topic_to_entry.items():
                if any(word in k.lower() for word in topic.lower().split()[:3]):
                    entry = v
                    break

        if not entry:
            print(f"\n  [SKIP] No entry found for: {topic[:50]}...")
            continue

        synthesized = entry.get("content", "")
        print(f"\n  Topic: {topic[:55]}...")
        print(f"  Content length: {len(synthesized)} chars")

        scores = judge_synthesis(topic, turns, synthesized)
        synth_results.append({"topic": topic, **scores})

        cov = scores.get("coverage", 0)
        fai = scores.get("faithfulness", 0)
        coh = scores.get("coherence", 0)
        avg = (cov + fai + coh) / 3

        print(f"  coverage    {cov}/5  [{fmt_bar(cov)}]")
        print(f"  faithfulness {fai}/5  [{fmt_bar(fai)}]")
        print(f"  coherence   {coh}/5  [{fmt_bar(coh)}]")
        print(f"  avg: {avg:.2f}/5  {grade(avg)}")
        print(f"  feedback: {scores.get('feedback', '')}")

    # Section A summary
    if synth_results:
        all_cov = [r.get("coverage", 0) for r in synth_results]
        all_fai = [r.get("faithfulness", 0) for r in synth_results]
        all_coh = [r.get("coherence", 0) for r in synth_results]
        avg_cov = sum(all_cov) / len(all_cov)
        avg_fai = sum(all_fai) / len(all_fai)
        avg_coh = sum(all_coh) / len(all_coh)
        section_a_avg = (avg_cov + avg_fai + avg_coh) / 3
        print(f"\n  ── Section A averages ({len(synth_results)} entries) ──")
        print(f"  coverage     {avg_cov:.2f}/5")
        print(f"  faithfulness {avg_fai:.2f}/5")
        print(f"  coherence    {avg_coh:.2f}/5")
        print(f"  SECTION A SCORE: {section_a_avg:.2f}/5  {grade(section_a_avg)}")
    else:
        section_a_avg = 0.0

    # ═══════════════════════════════════════════════════════════════════════════
    print("\n" + "═" * 65)
    print("  SECTION B — Q&A ACCURACY & QUALITY")
    print("  Dimensions: factual_accuracy · completeness · faithfulness · clarity  (each 1–5)")
    print("═" * 65)

    qa_results: list[dict] = []

    for i, case in enumerate(QA_EVAL_CASES, start=1):
        q = case["question"]
        gt = case["ground_truth"]
        key_facts = case["key_facts"]

        print(f"\n  Q{i}: {q}")

        r = api_post("/query", {"question": q, "session_id": f"quality-eval-{i}"})
        if r.status_code != 200:
            print(f"  ERROR: /query returned {r.status_code} — {r.text[:80]}")
            qa_results.append({"question": q, "factual_accuracy": 0, "completeness": 0,
                                "faithfulness": 0, "clarity": 0, "feedback": "API error"})
            continue

        d = r.json()
        answer = d.get("answer", "")
        sources = [s.get("sme_name", "?") for s in (d.get("sources") or [])]
        rtype = d.get("response_type", "?")
        grounded = d.get("grounded", False)

        print(f"  response_type={rtype}, grounded={grounded}, sources={sources}")
        print(f"  answer preview: {answer[:120]}{'...' if len(answer) > 120 else ''}")

        if rtype != "answer" or not grounded:
            # Not a grounded answer — assign low scores automatically, no need to judge
            scores = {
                "factual_accuracy": 1, "completeness": 1, "faithfulness": 1, "clarity": 3,
                "feedback": f"Not a grounded answer (response_type={rtype}, grounded={grounded})",
            }
        else:
            scores = judge_qa(q, gt + [f"Key facts to include: {', '.join(key_facts)}"],
                              answer, sources)

        qa_results.append({"question": q, **scores})

        fa  = scores.get("factual_accuracy", 0)
        comp = scores.get("completeness", 0)
        fai = scores.get("faithfulness", 0)
        cla = scores.get("clarity", 0)
        avg = (fa + comp + fai + cla) / 4

        print(f"  factual_accuracy  {fa}/5  [{fmt_bar(fa)}]")
        print(f"  completeness      {comp}/5  [{fmt_bar(comp)}]")
        print(f"  faithfulness      {fai}/5  [{fmt_bar(fai)}]")
        print(f"  clarity           {cla}/5  [{fmt_bar(cla)}]")
        print(f"  avg: {avg:.2f}/5  {grade(avg)}")
        print(f"  feedback: {scores.get('feedback', '')}")

    # Section B summary
    if qa_results:
        dims = ["factual_accuracy", "completeness", "faithfulness", "clarity"]
        dim_avgs = {d: sum(r.get(d, 0) for r in qa_results) / len(qa_results) for d in dims}
        section_b_avg = sum(dim_avgs.values()) / len(dims)
        print(f"\n  ── Section B averages ({len(qa_results)} questions) ──")
        for dim, avg in dim_avgs.items():
            print(f"  {dim:<20} {avg:.2f}/5")
        print(f"  SECTION B SCORE: {section_b_avg:.2f}/5  {grade(section_b_avg)}")
    else:
        section_b_avg = 0.0

    # ═══════════════════════════════════════════════════════════════════════════
    # Overall
    print("\n" + "=" * 65)
    print("  OVERALL QUALITY SCORE SUMMARY")
    print("=" * 65)

    # Weighted: synthesis 40%, Q&A 60% (Q&A is the core user-facing capability)
    overall = section_a_avg * 0.4 + section_b_avg * 0.6
    overall_100 = overall / 5 * 100

    print(f"  Section A — Synthesis   {section_a_avg:.2f}/5  (weight 40%)")
    print(f"  Section B — Q&A         {section_b_avg:.2f}/5  (weight 60%)")
    print(f"  ─────────────────────────────────────────────────────────")
    print(f"  OVERALL QUALITY SCORE:  {overall:.2f}/5  →  {overall_100:.1f}/100")
    print(f"  GRADE: {grade(overall)}")

    if overall >= 4.0:
        print("\n  QUALITY TARGET MET (≥ 4.0/5)")
    else:
        gap = 4.0 - overall
        print(f"\n  Need +{gap:.2f} to reach 4.0/5 quality target")

    print("=" * 65)
    print()


if __name__ == "__main__":
    main()
