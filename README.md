# EngDesign verifier audit

An audit of the checkers in the EngDesign engineering-design benchmark (commit c8ec338), and a
rescoring of its stored model responses with corrected checkers on six tasks.

- `writeup.md`: the question, method, results and limits.
- `AI_USE.md`: what was done with Claude Code and what was done by a person.
- `LICENSE`: MIT, for this repository's code, data and text.
- `THIRD_PARTY_NOTICES.md`: EngDesign's MIT license and what is quoted from it.
- `SOURCES.md`: the engineering references behind the stricter checks.

The XG_13 findings (a NaN settling time compared with a string, and the overshoot compared in
the wrong units) were first reported by carrollco in EngDesign issue #2.

## Reproduce

Needs git, Python 3.12, about 120 MB of disk for the EngDesign clone, and no paid tools. From the
root of a clone of this repository:

```
git clone -q https://github.com/AGI4Engineering/EngDesign vendor/EngDesign && git -C vendor/EngDesign checkout -q c8ec338
python3.12 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
./reproduce.sh
```

`reproduce.sh` rebuilds the files below and overwrites the committed copies. Afterwards,
`git status --short` shows any file that came out different.

| Output | Script | Built from |
|---|---|---|
| `static_audit.csv` | `src/build_static_audit.py` | `audit_parts/` (agent rows, blind re-checks, lead verifications) |
| `stored_scores.csv` | `src/score_stored.py` | stored logs and evaluators for AV_02, AV_03, XG_13, ZH_02, ZH_03, ZH_04 |
| `zc01_stability.csv` | `src/zc01_check.py` | ZC_01 stored logs (four stability methods, two H-inf methods) |
| `leaderboard_rows.csv`, `leaderboard_tasks.csv`, `leaderboard_models.csv` | `src/leaderboard.py` | stored logs and evaluators for ZC_01, XZ_01, XW_02, libin2_03, XG_13, XG_07 |
| `figures/leaderboard_before_after.png`, `.svg` | `src/chart.py` | `leaderboard_models.csv` |

The bootstrap uses a fixed seed, so the CSVs are identical on every run with the pinned
versions in `requirements.txt`.

Unit tests (about a minute): `.venv/bin/python -I -m unittest discover -s tests`

## Not in this repository

- `vendor/`: the EngDesign clone, made by step 1.
- `sources/`: local copies of the references in `SOURCES.md`. Two are copyrighted.
- Upstream issue drafts and the working plan, which are not yet ready to share.

Nothing in MATLAB, Cadence, Vivado, Octave or Icarus is run. For the MATLAB tasks ZC_01 and
XG_07, the original verdict is the one recorded in EngDesign's logs.
