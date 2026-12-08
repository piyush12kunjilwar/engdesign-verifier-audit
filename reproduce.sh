#!/usr/bin/env bash
# Rebuild every CSV and the chart from audit_parts/ and the pinned EngDesign clone.
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python
PIN=c8ec338cc5f846d792d93728b00c9448111139e5
[ -d vendor/EngDesign/tasks ] || { echo "vendor/EngDesign is missing: run README step 1"; exit 1; }
[ "$(git -C vendor/EngDesign rev-parse HEAD)" = "$PIN" ] || { echo "vendor/EngDesign is not at $PIN"; exit 1; }
"$PY" -I src/build_static_audit.py   # static_audit.csv
"$PY" -I src/score_stored.py         # stored_scores.csv
"$PY" -I src/zc01_check.py           # zc01_stability.csv
"$PY" -I src/leaderboard.py          # leaderboard_rows.csv, leaderboard_tasks.csv, leaderboard_models.csv
"$PY" -I src/chart.py                # figures/leaderboard_before_after.png and .svg
echo "Done. In a git checkout, 'git status --short' lists any output that differs from the committed one."
