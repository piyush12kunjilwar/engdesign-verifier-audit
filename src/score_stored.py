"""Score every stored model response for the 6 run tasks with the original and hardened verifiers.

Writes stored_scores.csv (one row per stored log) and prints flip counts. A flip is a log the
original verifier passes and a hardened verifier fails. The hardened verifier is additive, so the
reverse cannot happen.

Run: .venv/bin/python -I src/score_stored.py
"""
from __future__ import annotations

import csv
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hardened import evaluate  # noqa: E402
from replay import OPEN, parse_config, recorded_pass  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TASKS = ["AV_02", "AV_03", "XG_13", "ZH_02", "ZH_03", "ZH_04"]


def main():
    out = []
    for task in TASKS:
        for f in sorted(glob.glob(os.path.join(OPEN, task, "logs", "*.jsonl"))):
            text = open(f).read()
            try:
                cfg = parse_config(text)
            except (ValueError, SyntaxError):
                cfg = None
            name = os.path.basename(f).replace(f"{task}_log_", "").replace(".jsonl", "")
            if cfg is None:
                out.append({"task": task, "log": name, "parsed": False})
                continue
            r = evaluate(task, cfg)
            failed = [c["name"] for c in r["checks"] if c["ok"] is not True and c["tier"] in (1, 2)]
            out.append({"task": task, "log": name, "parsed": True,
                        "recorded_pass": recorded_pass(text),
                        "original_pass": r["original_pass"],
                        "hardened_t1_pass": r["hardened_t1_pass"],
                        "hardened_t12_pass": r["hardened_t12_pass"],
                        "hardened_t1_sensitivity_pass": r["hardened_t1_sensitivity_pass"],
                        "failed_checks": ";".join(failed)})
    cols = ["task", "log", "parsed", "recorded_pass", "original_pass", "hardened_t1_pass",
            "hardened_t12_pass", "hardened_t1_sensitivity_pass", "failed_checks"]
    with open(os.path.join(ROOT, "stored_scores.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    for task in TASKS + ["ALL"]:
        rs = [r for r in out if r["parsed"] and (task == "ALL" or r["task"] == task)]
        n_un = sum(1 for r in out if not r["parsed"] and (task == "ALL" or r["task"] == task))
        o = sum(r["original_pass"] for r in rs)
        f1 = sum(r["original_pass"] and not r["hardened_t1_pass"] for r in rs)
        f12 = sum(r["original_pass"] and not r["hardened_t12_pass"] for r in rs)
        fs = sum(r["original_pass"] and not r["hardened_t1_sensitivity_pass"] for r in rs)
        print(f"{task}: logs {len(rs)} (+{n_un} unparsed) original passes {o}; flips T1 {f1}, "
              f"T1+T2 {f12}, T1 sensitivity {fs}")


if __name__ == "__main__":
    main()
