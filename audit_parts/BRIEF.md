# Static verifier audit brief (code reading only)

Repo: <project root>/vendor/EngDesign (EngDesign benchmark, commit c8ec338).
Each task folder tasks/<TASK>/ has LLM_prompt.txt (the task given to the model), evaluate.py (the checker),
sometimes *.m MATLAB files, output_structure.py (answer schema), solution.txt (reference design), rubrics.txt,
evaluation_pipeline.txt. EngDesign-Open/<TASK>/ copies are identical to tasks/<TASK>/ apart from whitespace;
audit tasks/<TASK>/.

Goal per task: list every requirement the prompt states about the design (thresholds, ranges, units,
constraints, required outputs), then find the checker code (evaluate.py and any .m or helper file it calls)
that tests it, and compare.

RULES
- Read only. Do NOT run any code, do NOT install anything, do NOT use MATLAB/Octave/Cadence, no network.
  Use Read/Grep/Bash(cat, grep -n, sed -n) only.
- Never guess. "confirmed" only when the prompt text and checker code alone settle it with at most trivial
  arithmetic (e.g. prompt says 0.2 s, code compares with 2). If settling it needs running code, knowing a
  library's behaviour you are not sure of, intent you cannot read from the text, or the reference's numeric
  performance, mark "unconfirmed" and say what would settle it.
- Library facts you rely on (e.g. "control.step_info returns Overshoot in percent") must be stated in the
  evidence field as an assumption, and the row is "unconfirmed" unless the code itself shows it.
- If the checker is an LLM judge or a rubric scored by humans, record category "llm_or_rubric_judge", status "unconfirmed".
- Quote exact text. Give line numbers from the actual files (use grep -n or sed -n).

OUTPUT: append one JSON object per line to the file named in your task, fields:
{"task": "XG_13",
 "tool": "python|matlab|octave|cadence|other",
 "req": "short name of the prompt requirement, or '-' for a whole-task note",
 "prompt_ref": "LLM_prompt.txt:L11 'Settling time: T_s < 0.2 seconds'",
 "checker_ref": "evaluate.py:L46 'SettlingTime >= 2'  (or 'none' if nothing checks it)",
 "category": "ok | looser_threshold | stricter_threshold | missing_check | unit_error | nan_or_exception | reference_fails_prompt | wrong_formula | llm_or_rubric_judge | other",
 "status": "ok | confirmed | unconfirmed",
 "severity": "high | medium | low | none",
 "evidence": "one or two sentences: what differs and why",
 "settle_by": "what would settle an unconfirmed row ('' otherwise)"}

Severity: high = the checker can PASS a design that violates a stated requirement (false pass).
medium = the checker can FAIL a design that meets the prompt (false fail), or a false pass limited to a
secondary output. low = affects partial score only, or cosmetic. none = ok rows.

Write one row per prompt requirement (ok rows too, briefly), plus a row for exception handling if the
checker wraps everything in try/except that returns pass=True or swallows NaN in a way that can pass.
When done, reply with: tasks covered, rows written, and the list of rows you marked confirmed (task, req,
category, severity) so the lead can verify them. Keep the reply under 400 words.

(For publication, the local absolute path on line 3 was replaced with `<project root>`. Nothing else in this brief was changed.)
