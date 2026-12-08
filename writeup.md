# How much of an engineering-design leaderboard is the verifier?

Draft, 2026-12-08. Not posted or sent. Every number below is read from a CSV in this repo; the
file is named next to it.

## The question

EngDesign (AGI4Engineering/EngDesign, commit c8ec338) scores language models on 101 engineering
design tasks. Each ships a checker that turns a model's design into pass or fail. I wanted to
know how often that checker gets the verdict wrong, in either direction, and whether fixing the
checkers changes which model looks best.

## In short

On six tasks, rescoring 204 stored model responses with corrected checkers changed 45 verdicts:
27 of the 64 original passes do not meet the prompt, and 18 responses that do meet it had been
failed. I chose these six because a fix could be run on them without paid tools, not at random.
So 27 of 64 and 45 of 204 describe these six tasks, not the whole benchmark. Model ranks move
too, but the intervals are too wide to say that any single model moved.

## Why verifier quality matters for RL

A benchmark checker is a reward function waiting to be used. If a lab trains on tasks like
these with verifiable rewards, the checker decides what gets reinforced. A fake pass pays the
policy for a wrong design, and gradient ascent on that reward makes the wrong design more
likely. One-shot models hit these gaps by accident; a policy under optimization pressure
searches for them. A false fail does the opposite harm: a correct design earns nothing, and on
a task where no answer can pass, the task adds cost and no signal. I did not train anything;
this is the motivation, not a measured effect.

## Method

1. **Static audit of all 101 checkers** (`static_audit.csv`). Six Claude agents read each
   task's prompt and checker and wrote one row per prompt requirement, 585 rows in all. Three
   blind agents re-read the high-severity rows without seeing the first verdict. The lead Claude
   Code session settled disputed and headline rows, backed by a unit test, a run on a scratch
   copy, or a recomputation from stored logs. I set the rules, made the scope and ground-truth
   calls, and reviewed the results at each stage. Rows where a blind agent could not settle the question, or
   disagreed on direction, are held as unconfirmed until I review them.
2. **Stored responses.** The repo ships logs for 12 models, 3 attempts each. I rescored those.
3. **Corrected leaderboard** (`leaderboard_rows.csv`, `leaderboard_tasks.csv`,
   `leaderboard_models.csv`). For the six tasks where a fix runs without paid tools, I rescored
   every stored response with a check that corrects only the confirmed bug, in both directions.
   For the MATLAB tasks ZC_01 and XG_07, the original verdict is the recorded one and the fixed
   verdict is recomputed in Python from logged values. Intervals are 95% cluster-bootstrap over tasks, then attempts.

Included: ZC_01 (stability logic), XZ_01 (path collision), XW_02 (file path), libin2_03 (units
and tolerance), XG_13 (settling time and overshoot, read as the prompt states them), XG_07
(attenuation threshold). Excluded: every other task. Most need MATLAB, Cadence or Vivado to
rescore. The NS_PA_SS Verilog tasks need Icarus, which I did not install. The remaining Python
tasks have no fix written and tested yet.

## Result

The original checkers pass 64 of the 204 responses and the fixed checks pass 55
(`leaderboard_tasks.csv`), a net change of 9 that hides 45 flipped verdicts.

| Task | Responses | Original passes | Fixed passes | Fake passes removed | False fails recovered |
|---|---|---|---|---|---|
| ZC_01 | 36 | 31 | 14 | 17 | 0 |
| XZ_01 | 36 | 24 | 17 | 7 | 0 |
| XW_02 | 36 | 0 | 17 | 0 | 17 |
| libin2_03 | 36 | 0 | 1 | 0 | 1 |
| XG_13 | 30 | 6 | 4 | 2 | 0 |
| XG_07 | 30 | 3 | 2 | 1 | 0 |

The ranking moves (`leaderboard_models.csv`, `figures/leaderboard_before_after.png`). 9 of 12
models change rank. gemini_pro stays first, 50.0% to 61.1%. deepseek_r1 rises from 9th to 3rd
and 4o falls from 5th to 10th (33.3% to 11.1%). The two deepseek models have no XG_13 or XG_07
logs, so they are scored on four tasks; the CSV also has a ranking on the four tasks every
model shares.

Every per-model change has a 95% interval that includes zero; the widest spans 125 points.
What the data supports is that the corrections are as large as the gaps between models, so
these checkers cannot rank models at the resolution a leaderboard implies.

## Findings in both directions

**Fake passes.**
- ZC_01: the stability check passes if any eigenvalue of the first vertex lies in the left
  half plane. 17 of 31 recorded passes are not robustly stable and 16 are not even nominally
  stable (`zc01_stability.csv`). Three eigenvalue solvers and a Hurwitz test that uses none
  agree on all 36 logs.
- XZ_01: only listed nodes are tested against obstacles. 5 of 24 passes step across a wall
  between two listed nodes. 2 more list their nodes as strings, which the check can never
  match, and both put a node on a wall.
- XG_13 and XG_07: thresholds that do not match the prompt let 2 and 1 responses through.

**False fails.**
- XW_02: the checker reads a relative path that the reference functions reject, so no
  response can pass. 17 of 36 pass once the path is absolute.
- libin2_03: the metadata overhead is compared as a fraction against a percentage, with a
  1e-6 tolerance on values reported to four decimals. One response passes once both are fixed.

Across all 101 tasks, 299 audit rows are confirmed and 122 of those are high severity, spanning
64 tasks (`static_audit.csv`). Many confirmed gaps go unused by any stored response:
on AV_02, ZH_03 and ZH_04 my stricter checks flip none of 51 stored passes
(`stored_scores.csv`). Those gaps show what an optimizer could find, not what any model did.

## Credit

The XG_13 findings, a NaN settling time compared with a string and the overshoot compared in
the wrong units, were first reported by carrollco in EngDesign issue #2. Those two findings are theirs.

## Limits

- The audit is code reading by AI agents, with blind and lead re-checks. Agreement between
  agents is not proof, and the blind agents saw the requirement wording, which can prime
  agreement.
- 159 confirmed rows rest on a single agent's read. They are labelled in the CSV and none is a
  headline finding here.
- Nothing in MATLAB, Cadence or Vivado was executed. ZC_01 and XG_07 are fixed from logged
  values, not by running the original checker.
- Three attempts per model, on six tasks chosen because they could be fixed (see the top).
- I am not a control or circuit engineer; an engineer's review is drafted, not done.

## What I would do next

1. Get the engineer review and send one message to the EngDesign authors with the fixes.
2. Write and test fixes for the remaining Python tasks, then rescore with Octave and Icarus
   where the checkers allow it.
3. Measure the RL argument directly: sample many designs per task from one model, select
   against the original checker and against the fixed one, and count how fast the fake-pass
   share grows with selection pressure.
