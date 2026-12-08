"""Dumbbell chart: per-model pass rate before and after the fixes (scope all6), from leaderboard_models.csv.

Run: .venv/bin/python -I src/chart.py  ->  figures/leaderboard_before_after.png and .svg
Colours: one hue, two shades (ordinal check passed with the dataviz validator: #7fb2ea, #1a5fb0).
Before is a hollow ring, after a filled dot, so the two are not told apart by colour alone.
"""
from __future__ import annotations

import csv
import os

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["svg.hashsalt"] = "engdesign-verifier-audit"  # stable SVG ids across runs
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BEFORE, AFTER, LINE = "#7fb2ea", "#1a5fb0", "#c8c8c8"
TEXT, TEXT2, GRID = "#191919", "#666666", "#ececec"


def main():
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "leaderboard_models.csv")))
            if r["scope"] == "all6"]
    rows.sort(key=lambda r: (float(r["pass_after"]), float(r["pass_before"])))
    fig, ax = plt.subplots(figsize=(7.2, 5.2), dpi=160)
    for i, r in enumerate(rows):
        b, a = 100 * float(r["pass_before"]), 100 * float(r["pass_after"])
        ax.plot([b, a], [i, i], color=LINE, lw=2, zorder=1, solid_capstyle="round")
        ax.scatter([b], [i], s=64, facecolor="white", edgecolor=BEFORE, linewidth=2, zorder=3)
        ax.scatter([a], [i], s=64, color=AFTER, edgecolor="white", linewidth=1.5, zorder=4)
    labels = [f"{r['model']}  (n={r['responses']}{', 4 tasks' if int(r['responses']) < 18 else ''})"
              for r in rows]
    ax.set_yticks(range(len(rows)), labels, color=TEXT, fontsize=8.5)
    ax.set_xlim(-3, 75)
    ax.set_xticks(range(0, 80, 10), [f"{x}%" for x in range(0, 80, 10)], color=TEXT2, fontsize=8)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(length=0)
    ax.set_xlabel("Pass rate on ZC_01, XZ_01, XW_02, libin2_03, XG_13, XG_07 (stored responses)",
                  color=TEXT2, fontsize=8)
    ax.set_title("EngDesign pass rate per model, original verifiers vs fixed checks",
                 color=TEXT, fontsize=10.5, loc="left", pad=22)
    ax.scatter([], [], s=64, facecolor="white", edgecolor=BEFORE, linewidth=2, label="original verifiers")
    ax.scatter([], [], s=64, color=AFTER, label="fixed checks")
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=8,
              labelcolor=TEXT, borderaxespad=0.2, handletextpad=0.3)
    widest = max(100 * (float(r["after_hi"]) - float(r["after_lo"])) for r in rows)
    fig.text(0.01, 0.01, f"95% cluster-bootstrap intervals over tasks are up to {widest:.0f} points wide "
             "per model; see leaderboard_models.csv.", color=TEXT2, fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    os.makedirs(os.path.join(ROOT, "figures"), exist_ok=True)
    for ext in ("png", "svg"):
        # No date in the file metadata, so a rebuild is byte-identical.
        meta = {"Date": None} if ext == "svg" else {}
        fig.savefig(os.path.join(ROOT, "figures", f"leaderboard_before_after.{ext}"), facecolor="white",
                    metadata=meta)


if __name__ == "__main__":
    main()
