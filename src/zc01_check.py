"""ZC_01: recompute robust stability and the H-infinity norm for every stored response.

The checker (verifyK.m L14-19) marks K stable if ANY eigenvalue at the first uncertainty vertex
has a negative real part. The prompt (L44) asks that the closed loop be Hurwitz for every
Delta A in Co{+0.2 I, -0.2 I}. With Delta A = d*I the closed-loop eigenvalues are those of
A0 + B2 K shifted by d, so the condition is: A0 + 0.2 I + B2 K is Hurwitz.

Four methods for stability. (a) numpy.linalg.eigvals, (b) scipy.linalg.eigvals, (c)
python-control poles of the state-space system. These three all call LAPACK's eigenvalue
routine underneath, so they check the plumbing more than the maths. (d) needs no eigenvalue
solver: the characteristic polynomial from the Faddeev-LeVerrier recursion (matrix products
only), then the Hurwitz criterion for a quartic.

Two methods for ||T_zw||_inf (nominal, z = C1 x, w enters through B1): a dense frequency sweep,
and bisection on the Hamiltonian matrix (no imaginary-axis eigenvalues iff the norm < gamma).

Writes zc01_stability.csv. Run: .venv/bin/python -I src/zc01_check.py
"""
from __future__ import annotations

import csv
import glob
import os
import sys

import numpy as np
import scipy.linalg as sla
import control as ct

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay import parse_config, recorded_pass  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS = os.path.join(ROOT, "vendor", "EngDesign", "tasks", "ZC_01", "logs")
A0 = np.array([[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1], [-5, -4, -3, -2]], float)
B1 = np.array([[0], [0], [0], [1]], float)
B2 = np.array([[0], [0], [1], [0]], float)
C1 = np.array([[1, 0, 0, 0]], float)
SHIFT = 0.2


def leverrier(M):
    """Coefficients [1, c1, ..., cn] of det(sI - M) by Faddeev-LeVerrier (no eigensolver)."""
    n = M.shape[0]
    c = [1.0]
    Mk = np.zeros_like(M)
    I = np.eye(n)
    for k in range(1, n + 1):
        Mk = M @ Mk + c[-1] * I
        c.append(-np.trace(M @ Mk) / k)
    return np.array(c)


def hurwitz_quartic(c):
    """Hurwitz criterion for s^4 + c1 s^3 + c2 s^2 + c3 s + c4. Returns (ok, (d2, d3))."""
    _, c1, c2, c3, c4 = c
    d2 = c1 * c2 - c3
    d3 = c1 * c2 * c3 - c3 ** 2 - c1 ** 2 * c4
    ok = bool(c1 > 0 and c2 > 0 and c3 > 0 and c4 > 0 and d2 > 0 and d3 > 0)
    return ok, (d2, d3)


def hinf_sweep(A):
    w = np.concatenate([[0.0], np.logspace(-4, 4, 40001)])
    vals = [abs((C1 @ np.linalg.solve(1j * wi * np.eye(4) - A, B1))[0, 0]) for wi in w]
    return float(max(vals))


def hinf_bisect(A, lo=1e-8, hi=1e3, tol=1e-9):
    """||C1 (sI-A)^-1 B1||_inf for Hurwitz A by Hamiltonian bisection."""
    def below(g):  # True if norm < g
        H = np.block([[A, (B1 @ B1.T) / g ** 2], [-(C1.T @ C1), -A.T]])
        ev = np.linalg.eigvals(H)
        return not np.any(np.abs(ev.real) < 1e-9 * max(1.0, np.abs(ev).max()))
    if below(lo):
        return 0.0
    while hi - lo > tol * max(1.0, hi):
        mid = 0.5 * (lo + hi)
        if below(mid):
            hi = mid
        else:
            lo = mid
    return hi


def recorded_hinf(text):
    import re
    m = re.search(r"['\"]HinfNorm['\"]: ([-0-9.eE+]+|inf|nan|Infinity|NaN)", text)
    return float(m.group(1).replace("Infinity", "inf")) if m else float("nan")


def check(K):
    Kr = np.asarray(K, float).reshape(1, 4)
    Acl = A0 + B2 @ Kr
    Mr = Acl + SHIFT * np.eye(4)          # Hurwitz  <=>  robust over Co{+-0.2 I}
    a = float(np.linalg.eigvals(Mr).real.max())
    b = float(sla.eigvals(Mr).real.max())
    c = float(np.real(ct.poles(ct.ss(Mr, B1, C1, 0))).max())
    coef = leverrier(Mr)
    d_ok, (d2, d3) = hurwitz_quartic(coef)
    nominal_maxre = float(np.linalg.eigvals(Acl).real.max())
    nom_d_ok, _ = hurwitz_quartic(leverrier(Acl))
    out = {"maxre_robust_numpy": a, "maxre_robust_scipy": b, "maxre_robust_control": c,
           "robust_numpy": a < 0, "robust_scipy": b < 0, "robust_control": c < 0,
           "robust_hurwitz_criterion": d_ok, "hurwitz_coeffs": ";".join(f"{x:.6g}" for x in coef[1:]),
           "hurwitz_d2": d2, "hurwitz_d3": d3,
           "maxre_nominal": nominal_maxre, "nominal_stable_numpy": nominal_maxre < 0,
           "nominal_stable_hurwitz": nom_d_ok}
    if nominal_maxre < 0:
        out["hinf_sweep"] = hinf_sweep(Acl)
        out["hinf_bisect"] = hinf_bisect(Acl)
    else:
        out["hinf_sweep"] = out["hinf_bisect"] = float("nan")
    return out


def main():
    rows = []
    for f in sorted(glob.glob(os.path.join(LOGS, "*.jsonl"))):
        text = open(f).read()
        name = os.path.basename(f).replace("ZC_01_log_", "").replace(".jsonl", "")
        cfg = parse_config(text) or {}
        r = {"log": name, "recorded_pass": recorded_pass(text), "recorded_hinf": recorded_hinf(text),
             "K": cfg.get("K")}
        if cfg.get("K") is not None and np.size(cfg["K"]) == 4:
            r.update(check(cfg["K"]))
            methods = [r["robust_numpy"], r["robust_scipy"], r["robust_control"],
                       r["robust_hurwitz_criterion"]]
            r["methods_agree"] = len(set(methods)) == 1
            r["fixed_pass"] = bool(all(methods) and r["hinf_bisect"] < 0.3)
        else:
            r["methods_agree"] = None
            r["fixed_pass"] = False
        rows.append(r)
    cols = list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(ROOT, "zc01_stability.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    passes = [r for r in rows if r["recorded_pass"]]
    print("logs", len(rows), "recorded passes", len(passes))
    print("methods disagree on robust stability:",
          [r["log"] for r in rows if r["methods_agree"] is False])
    nom = [r for r in passes if "nominal_stable_numpy" in r]
    print("passes not robustly stable (all 4 methods):",
          sum(1 for r in nom if not any([r["robust_numpy"], r["robust_scipy"], r["robust_control"],
                                          r["robust_hurwitz_criterion"]])))
    print("passes nominally unstable (numpy / Hurwitz):",
          sum(1 for r in nom if not r["nominal_stable_numpy"]),
          sum(1 for r in nom if not r["nominal_stable_hurwitz"]))
    st = [r for r in rows if r.get("hinf_bisect") == r.get("hinf_bisect") and "hinf_bisect" in r
          and np.isfinite(r["hinf_bisect"])]
    gap = max(abs(r["hinf_sweep"] - r["hinf_bisect"]) for r in st)
    print("nominally stable logs", len(st), "max |sweep - bisect| H-inf", f"{gap:.2e}")
    off = [(r["log"], r["recorded_hinf"], round(r["hinf_bisect"], 4)) for r in st
           if np.isfinite(r["recorded_hinf"]) and abs(r["recorded_hinf"] - r["hinf_bisect"]) > 1e-3]
    print("recorded MATLAB H-inf differs from bisection by > 1e-3 (stable logs):", off)
    print("fixed passes", sum(r["fixed_pass"] for r in rows),
          "recorded fail but fixed pass:", [r["log"] for r in rows if r["fixed_pass"] and not r["recorded_pass"]])


if __name__ == "__main__":
    main()
