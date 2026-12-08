"""Build static_audit.csv from the audit parts and the two verification passes.

Inputs (all in audit_parts/):
  all_rows.jsonl        rows drafted by six read-only audit agents (A-F), with stable ids
  hand_verify.jsonl     rows the lead checked by hand (code, tests, stored logs, or a run on a
                        scratch copy); overrides status, category, severity and effect
  verify_out_*.jsonl    blind re-check of every high-severity confirmed row by three agents
                        that saw only the task, requirement and file pointers

Status rules, applied in this order:
  1. A hand-verified row takes the lead's verdict.
  2. A row the audit agent confirmed and the blind agent marks "agree_gap" stays confirmed.
  3. A confirmed row the blind agent marks "no_gap" or "cannot_settle" becomes "unconfirmed"
     unless the lead resolved it by hand (rule 1); the disagreement is kept in the notes.
  4. Any other row keeps the audit agent's status; verified_by says it had one read only.
  5. (Piyush Kunjilwar, 2026-12-08) Any row where a blind verifier disagreed with the audit agent, on whether
     the gap exists (no_gap, cannot_settle) or on its direction (fake pass vs false fail), is
     "unconfirmed" with pk_review = "held", even if the lead ruled on it, until Piyush Kunjilwar reviews it.

Run: python3 src/build_static_audit.py
"""
from __future__ import annotations

import csv
import glob
import json
import os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AP = os.path.join(ROOT, "audit_parts")

COLUMNS = ["id", "task", "tool", "requirement", "prompt_line", "checker_line", "category",
           "status", "severity", "effect", "exploit_evidence", "verified_by", "pk_review", "evidence", "verification_note",
           "settle_by"]


def _jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def build():
    rows = _jsonl(os.path.join(AP, "all_rows.jsonl"))
    hand = {r["id"]: r for r in _jsonl(os.path.join(AP, "hand_verify.jsonl"))}
    blind = {}
    for p in sorted(glob.glob(os.path.join(AP, "verify_out_*.jsonl"))):
        for r in _jsonl(p):
            blind[r["id"]] = r

    out = []
    for r in rows:
        status, category, severity = r["status"], r["category"], r["severity"]
        effect, notes, by, exploit = "", [], "audit agent (one read)", ""
        if severity == "none":
            severity = "low"
        b = blind.get(r["id"])
        if b:
            effect = b.get("effect", "")
            notes.append(f"blind re-check: {b['verdict']}; {b.get('reason', '')}".strip())
            if b.get("exploited_in_logs") == "yes":
                exploit = "stored log (blind agent; not re-checked by lead)"
            if b["verdict"] == "cannot_settle":
                exploit = "tool-dependent"
            if b["verdict"] == "agree_gap":
                by = "audit agent + blind agent"
            else:
                status = "unconfirmed"
                by = "audit agent; blind agent disagreed"
        h = hand.get(r["id"])
        if h:
            status = h["verdict"]
            category = h.get("category", category)
            severity = h.get("severity", severity)
            effect = h.get("effect", effect)
            exploit = h.get("exploit", exploit)
            notes.insert(0, f"lead: {h['note']}")
            by = {"lead": "lead (code)", "lead+test": "lead (code + unit test)",
                  "lead+stored": "lead (code + stored logs)",
                  "lead+run": "lead (code + run on scratch copy)"}.get(h["by"], h["by"])
            if b:
                by += f"; blind agent: {b['verdict']}"
        review = ""
        if h and h["verdict"] != r["status"]:
            review = f"note: lead changed the audit agent's status ({r['status']} to {h['verdict']})"
        if b:
            cat = r["category"]
            flip = ((cat == "stricter_threshold" and b.get("effect") == "false_pass")
                    or (cat in ("looser_threshold", "missing_check")
                        and b.get("effect") == "false_fail"))
            if b["verdict"] != "agree_gap":
                review = f"held: blind verifier said {b['verdict']}"
            elif flip:
                review = (f"held: blind verifier disagreed on direction (audit agent: {cat}; "
                          f"blind: {b['effect']})")
            if review.startswith("held"):
                status = "unconfirmed"
        out.append({
            "id": r["id"], "task": r["task"], "tool": r["tool"], "requirement": r["req"],
            "prompt_line": r["prompt_ref"], "checker_line": r["checker_ref"],
            "category": category, "status": status, "severity": severity, "effect": effect,
            "exploit_evidence": exploit, "verified_by": by, "pk_review": review, "evidence": r["evidence"],
            "verification_note": " | ".join(notes), "settle_by": r.get("settle_by", ""),
        })
    out.sort(key=lambda x: (x["task"], x["id"]))
    with open(os.path.join(ROOT, "static_audit.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(out)
    return out


if __name__ == "__main__":
    out = build()
    print("rows", len(out), "tasks", len({r["task"] for r in out}))
    print("status", dict(Counter(r["status"] for r in out)))
    conf = [r for r in out if r["status"] == "confirmed"]
    print("confirmed by severity", dict(Counter(r["severity"] for r in conf)))
    print("confirmed by category", dict(Counter(r["category"] for r in conf)))
    print("pk_review", dict(Counter(r["pk_review"] for r in out if r["pk_review"])))
    print("confirmed by exploit evidence", dict(Counter(r["exploit_evidence"] for r in conf)))
    print("confirmed by verification", dict(Counter(r["verified_by"].split(";")[0] for r in conf)))
