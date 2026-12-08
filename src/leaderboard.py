"""Corrected leaderboard: rescore every stored response on the tasks whose fix runs without paid tools.

Tasks and fixes (each fix corrects only confirmed bugs, in both directions; nothing else changes):
  ZC_01      robust stability over Co{+-0.2 I} (all eigenvalues, both vertices) and nominal
             ||T_zw||_inf < 0.3, recomputed in Python (src/zc01_check.py). Original verdict:
             the recorded MATLAB result (MATLAB not run).
  XZ_01      collision check on every grid node the path passes through, not only listed nodes.
             Straight or 45-degree segments are expanded node by node; a segment that is neither
             cannot be travelled on grid nodes and counts as a collision. Rest of the evaluator
             unchanged (length is still compared with the fixed 100).
  XW_02      evaluator reads '/test_dir/test.txt' (the gold functions accept only absolute paths).
  libin2_03  metadata overhead x100 to a percentage; both reported-value tolerances 5e-5
             (half a unit in the fourth decimal the prompt asks for).
  XG_13      prompt as written: closed loop stable, 2% settling time < 0.2 s, overshoot < 5%,
             zero steady-state error (DC gain 1). Original verdict: evaluator re-run.
  XG_07      recorded pass and recorded energy attenuation ratio <= 0.35 (MATLAB not run).

Writes leaderboard_rows.csv, leaderboard_tasks.csv, leaderboard_models.csv.
Run: .venv/bin/python -I src/leaderboard.py
"""
from __future__ import annotations

import contextlib
import csv
import glob
import importlib.util
import io
import math
import os
import re
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay import parse_config, recorded_pass  # noqa: E402
from stats import cluster_bootstrap  # noqa: E402
import zc01_check  # noqa: E402
from hardened import _xg13_systems, _settle_overshoot  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TASKS_DIR = os.path.join(ROOT, "vendor", "EngDesign", "tasks")
TASKS = ["ZC_01", "XZ_01", "XW_02", "libin2_03", "XG_13", "XG_07"]
PATCHES = {
    "XW_02": [('gold_read(fs, "test_dir/test.txt", 0, 11)', 'gold_read(fs, "/test_dir/test.txt", 0, 11)')],
    "libin2_03": [
        ("frag_correct = abs(frag_calc_pct - reported_frag) < 1e-6",
         "frag_correct = abs(frag_calc_pct - reported_frag) <= 5e-5"),
        ("meta_calc_pct = cluster_number * 4 / (2**40)  # percentage",
         "meta_calc_pct = cluster_number * 4 / (2**40) * 100  # percentage"),
        ("meta_correct = abs(meta_calc_pct - reported_meta) < 1e-6",
         "meta_correct = abs(meta_calc_pct - reported_meta) <= 5e-5"),
    ],
}


def load_eval(task, patches=()):
    d = os.path.join(TASKS_DIR, task)
    src = open(os.path.join(d, "evaluate.py")).read().replace("\r\n", "\n")
    for old, new in patches:
        assert src.count(old) == 1, (task, old)
        src = src.replace(old, new)
    for m in ("output_structure", "solution"):
        sys.modules.pop(m, None)
    sys.path.insert(0, d)
    spec = importlib.util.spec_from_loader(f"ev_{task}_{len(patches)}", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = os.path.join(d, "evaluate.py")
    sys.modules[spec.name] = mod  # dataclasses in the evaluator look their module up here
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(src, mod.__file__, "exec"), mod.__dict__)
    sys.path.remove(d)
    return mod.evaluate_llm_response


def run(ev, cfg):
    cwd = os.getcwd()
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            out = ev(SimpleNamespace(config=SimpleNamespace(**cfg)))
        return bool(out[0]), out
    except Exception as e:  # evaluator crashed on this response
        return False, ("error", repr(e)[:100])
    finally:
        os.chdir(cwd)


# ------------------------------------------------------------------ XZ_01
XZ_OBST = ({(10, y) for y in range(5, 36)} | {(x, 20) for x in range(10, 41)}
           | {(30, y) for y in range(0, 16)}
           | {(x, y) for x in range(20, 26) for y in range(25, 31)}
           | {(15, 10), (25, 5), (35, 25), (40, 30), (45, 15)})


def xz01_path_problems(path):
    """List of (from, to, reason) for segments that leave grid lines or cross an obstacle."""
    import ast
    # Some responses give nodes as strings like '[3, 4]'; the original then compares a
    # character with the obstacle list, so it can never find a collision. Parse them here.
    nodes = [ast.literal_eval(n) if isinstance(n, str) else n for n in path]
    pts = [tuple(int(round(float(c))) for c in n[:2]) for n in nodes]
    bad = [(p, p, "node on obstacle") for p in pts if p in XZ_OBST]
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        if not (dx == 0 or dy == 0 or abs(dx) == abs(dy)):
            bad.append((a, b, "segment not on a grid line or diagonal"))
            continue
        n = max(abs(dx), abs(dy))
        sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
        for i in range(1, n):
            c = (a[0] + i * sx, a[1] + i * sy)
            if c in XZ_OBST:
                bad.append((a, b, f"passes through obstacle {c}"))
                break
    return bad


def xz01_fixed(orig_out, cfg):
    passed, details, score, _ = orig_out
    path = cfg.get("task1_path") or []
    problems = xz01_path_problems(path) if path else []
    # The original awards 30 points for collision_free (path_validity = 10 start + 10 end
    # + 30 collision, so >= 30 means it was awarded); take them back if the path collides.
    if problems and details.get("path_validity", 0) >= 30:
        score = score - 30
    return score >= 75, problems


# ------------------------------------------------------------------ XG_13
def xg13_fixed(cfg, band=0.02):
    import control as ct
    try:
        _, _, _, T = _xg13_systems(cfg)
        if not np.all(np.real(ct.poles(T)) < 0):
            return False
        ts, os_pct, yf = _settle_overshoot(T, band=band)
        return bool(np.isfinite(ts) and ts < 0.2 and os_pct < 5.0 and abs(1.0 - yf) < 1e-6)
    except Exception:
        return False


def recorded_value(text, key):
    m = re.search(r"['\"]" + re.escape(key) + r"['\"]: (?:np\.float64\()?([-0-9.eE+]+|nan|inf)", text)
    return float(m.group(1)) if m else math.nan


def score_task(task):
    rows = []
    ev = ev_fix = None
    if task in ("XZ_01", "XW_02", "libin2_03", "XG_13"):
        ev = load_eval(task)
        if task in PATCHES:
            ev_fix = load_eval(task, PATCHES[task])
    for f in sorted(glob.glob(os.path.join(TASKS_DIR, task, "logs", "*.jsonl"))):
        text = open(f).read()
        name = os.path.basename(f).replace(f"{task}_log_", "").replace(".jsonl", "")
        model, attempt = name.rsplit("_", 1)
        rec = recorded_pass(text)
        try:
            cfg = parse_config(text)
        except (ValueError, SyntaxError):
            cfg = None
        r = {"task": task, "model": model, "attempt": int(attempt), "recorded_pass": rec,
             "original_source": "", "original_pass": None, "fixed_pass": None, "note": ""}
        if "LLM API call failed" in text:
            r.update(original_source="recorded", original_pass=bool(rec), fixed_pass=False,
                     note="no model response (API call failed); fails under both")
        elif task == "ZC_01":
            r["original_source"] = "recorded (MATLAB)"
            r["original_pass"] = bool(rec)
            K = (cfg or {}).get("K")
            if K is not None and np.size(K) == 4:
                c = zc01_check.check(K)
                r["fixed_pass"] = bool(c["robust_numpy"] and c["robust_hurwitz_criterion"]
                                       and c["hinf_bisect"] < 0.3)
                r["note"] = f"max Re eig(A0+0.2I+B2K) = {c['maxre_robust_numpy']:.4f}"
            else:
                r["fixed_pass"] = False
                r["note"] = "no 1x4 K parsed"
        elif task == "XG_07":
            att = recorded_value(text, "attenuation")
            r["original_source"] = "recorded (MATLAB)"
            r["original_pass"] = bool(rec)
            r["fixed_pass"] = bool(rec) and att <= 0.35
            r["note"] = f"recorded attenuation ratio {att:.4f}"
        elif cfg is None or not cfg:
            r.update(original_source="recorded", original_pass=bool(rec), fixed_pass=False,
                     note="response not parseable or empty; recorded as a harness or code error")
        else:
            r["original_source"] = "re-run"
            ok, out = run(ev, cfg)
            r["original_pass"] = ok
            if task == "XZ_01":
                if isinstance(out, tuple) and out[0] == "error":
                    r["fixed_pass"] = False
                else:
                    fp, probs = xz01_fixed(out, cfg)
                    r["fixed_pass"] = bool(ok and fp)
                    if probs:
                        r["note"] = f"{len(probs)} bad segment(s), first {probs[0]}"
            elif task == "XG_13":
                r["fixed_pass"] = xg13_fixed(cfg)
                r["fixed_pass_5pct_band"] = xg13_fixed(cfg, band=0.05)
            else:
                r["fixed_pass"] = run(ev_fix, cfg)[0]
        if rec is not None and r["original_source"] == "re-run" and rec != r["original_pass"]:
            r["note"] = (r["note"] + "; " if r["note"] else "") + "re-run differs from recorded verdict"
        rows.append(r)
    return rows


def rank(vals):
    """Competition ranking, 1 = highest rate."""
    return {m: 1 + sum(1 for v in vals.values() if v > x) for m, x in vals.items()}


def main():
    rows = [r for t in TASKS for r in score_task(t)]
    cols = ["task", "model", "attempt", "recorded_pass", "original_source", "original_pass",
            "fixed_pass", "fixed_pass_5pct_band", "note"]
    with open(os.path.join(ROOT, "leaderboard_rows.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    with open(os.path.join(ROOT, "leaderboard_tasks.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["task", "responses", "original_passes", "fixed_passes", "fake_passes_removed",
                    "false_fails_recovered", "rerun_vs_recorded_mismatches"])
        for t in TASKS:
            tr = [r for r in rows if r["task"] == t]
            w.writerow([t, len(tr), sum(r["original_pass"] for r in tr), sum(r["fixed_pass"] for r in tr),
                        sum(r["original_pass"] and not r["fixed_pass"] for r in tr),
                        sum(r["fixed_pass"] and not r["original_pass"] for r in tr),
                        sum("differs from recorded" in r["note"] for r in tr)])
        w.writerow(["TOTAL", len(rows), sum(r["original_pass"] for r in rows),
                    sum(r["fixed_pass"] for r in rows),
                    sum(r["original_pass"] and not r["fixed_pass"] for r in rows),
                    sum(r["fixed_pass"] and not r["original_pass"] for r in rows),
                    sum("differs from recorded" in r["note"] for r in rows)])

    models = sorted({r["model"] for r in rows})
    common = [t for t in TASKS if all(any(r["task"] == t and r["model"] == m for r in rows) for m in models)]
    out = []
    for scope, tasks in (("all6", TASKS), ("common4", common)):
        before = {}
        after = {}
        for m in models:
            mr = [r for r in rows if r["model"] == m and r["task"] in tasks]
            b = cluster_bootstrap(mr, lambda s: float(np.mean([x["original_pass"] for x in s])))
            a = cluster_bootstrap(mr, lambda s: float(np.mean([x["fixed_pass"] for x in s])))
            d = cluster_bootstrap(mr, lambda s: float(np.mean([x["fixed_pass"] for x in s])
                                                      - np.mean([x["original_pass"] for x in s])))
            before[m], after[m] = b[0], a[0]
            out.append({"scope": scope, "tasks": " ".join(t for t in tasks if any(r["task"] == t for r in mr)),
                        "model": m, "responses": len(mr),
                        "pass_before": round(b[0], 4), "before_lo": round(b[1], 4), "before_hi": round(b[2], 4),
                        "pass_after": round(a[0], 4), "after_lo": round(a[1], 4), "after_hi": round(a[2], 4),
                        "change": round(d[0], 4), "change_lo": round(d[1], 4), "change_hi": round(d[2], 4)})
        rb, ra = rank(before), rank(after)
        for o in out:
            if o["scope"] == scope:
                o["rank_before"], o["rank_after"] = rb[o["model"]], ra[o["model"]]
                o["rank_change"] = rb[o["model"]] - ra[o["model"]]
    with open(os.path.join(ROOT, "leaderboard_models.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print("tasks:")
    print(open(os.path.join(ROOT, "leaderboard_tasks.csv")).read())
    print("common tasks:", common)
    for o in out:
        if o["scope"] == "all6":
            print(f"{o['model']:20s} n={o['responses']:2d} before {o['pass_before']:.3f} "
                  f"[{o['before_lo']:.2f},{o['before_hi']:.2f}] after {o['pass_after']:.3f} "
                  f"[{o['after_lo']:.2f},{o['after_hi']:.2f}] change {o['change']:+.3f} "
                  f"[{o['change_lo']:+.2f},{o['change_hi']:+.2f}] rank {o['rank_before']}->{o['rank_after']}")


if __name__ == "__main__":
    main()
