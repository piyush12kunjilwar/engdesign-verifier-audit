"""Assemble upstream issue drafts from static_audit.csv for tasks without a hand-written draft.

One file per task in drafts/upstream/auto/, for every task with at least one confirmed
high-severity row that had a second read (blind agent or lead). Each draft lists all confirmed
rows for that task, says how each was verified, and carries no suggested fix: fixes are only in
the hand-written drafts in drafts/upstream/. Nothing is posted.

Run: python3 src/draft_upstream.py
"""
from __future__ import annotations

import csv
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAND = {"NS_PA_SS_04", "libin2_03", "qjlim2_01", "RS_01", "XG_07", "XG_09", "XW_02", "HJ_01",
        "AV_02", "AV_03", "ZH_02", "ZH_03", "ZH_04"}
# XG_13 is covered by carrollco's EngDesign issue #2; NS_PA_SS_02-10 share one hand-written draft.
SKIP_PREFIX = ("NS_PA_SS",)
SKIP = {"XG_13"}
EFFECT = {"false_pass": "accepts a response that breaks the requirement",
          "false_fail": "rejects a response that meets the requirement",
          "both": "can accept bad and reject good responses",
          "none": "no effect on the verdict"}


def clean(s):
    return s.replace("—", ", ").replace("–", "-").strip()


def main():
    rows = list(csv.DictReader(open(os.path.join(ROOT, "static_audit.csv"))))
    by_task = defaultdict(list)
    for r in rows:
        if r["status"] == "confirmed":
            by_task[r["task"]].append(r)
    out_dir = os.path.join(ROOT, "drafts", "upstream", "auto")
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for task, rs in sorted(by_task.items()):
        if task in HAND or task in SKIP or task.startswith(SKIP_PREFIX):
            continue
        if not any(r["severity"] == "high" and not r["verified_by"].startswith("audit agent (one")
                   for r in rs):
            continue
        rs.sort(key=lambda r: ({"high": 0, "medium": 1, "low": 2}[r["severity"]], r["id"]))
        lines = [
            f"Title: {task}: evaluator does not test {len(rs)} prompt requirement(s) as stated",
            "",
            "<!-- AUTO-ASSEMBLED from static_audit.csv. Not yet re-read by the lead. Each finding",
            "says how it was verified. Re-check every line reference and rewrite before filing. -->",
            "",
            f"**Task:** {task}. Commit c8ec338. Found by reading the code for a verifier audit; the",
            "simulator or tool was not run unless a finding says so.",
            "",
        ]
        for i, r in enumerate(rs, 1):
            lines += [
                f"**{i}. {clean(r['requirement'])}** ({r['category'].replace('_', ' ')}, "
                f"{r['severity']} severity)",
                "",
                f"- Prompt: {clean(r['prompt_line'])}",
                f"- Checker: {clean(r['checker_line'])}",
                f"- What happens: {clean(r['evidence'])}",
            ]
            if r["effect"] in EFFECT:
                lines.append(f"- Effect: {EFFECT[r['effect']]}.")
            if r["exploit_evidence"]:
                lines.append(f"- Seen in stored logs or tested: {r['exploit_evidence']}.")
            lines += [f"- Verified by: {r['verified_by']} (audit row {r['id']}).", ""]
        lines.append("No fix is suggested here; happy to send one if the intended behaviour is confirmed.")
        with open(os.path.join(out_dir, f"{task}.md"), "w") as f:
            f.write("\n".join(lines) + "\n")
        written.append(task)
    print(len(written), "drafts:", " ".join(written))


if __name__ == "__main__":
    main()
