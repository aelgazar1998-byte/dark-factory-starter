# Task sheet (fill this in, hand it to the agent)

An agent can finish a job without asking you anything when the sheet has four
parts: the task, the sources it may use, the check that decides "done", and
the rule for when it must stop instead of guessing. If you cannot write the
check, the task is not ready to hand over.

## Task
One sentence: what exists now, what to change or build, and where.

## Source
The exact files, sheets or pages the agent may use. Nothing outside this
list counts as evidence - if a number is not in these sources, it must not
appear in the work.

## Check
The exact command that must pass, and what passing means. Example:
`python3 tools/check_numbers.py draft.md source.csv` exits 0.

## Stop rule
What the agent must do when the check keeps failing or a source is missing.
Example: "stop after 2 failed attempts and report what you tried and what
you need from me."

## Filled example

> **Task:** Write `report.md` summarising November trading for the shop from
> the ledger export; keep it under 15 lines.
> **Source:** `ledger_nov.csv` only (the file I attached). Do not open or
> quote anything else.
> **Check:** `python3 tools/check_numbers.py report.md ledger_nov.csv` exits 0
> (every number in the report exists in the ledger and no row marked old is
> quoted).
> **Stop rule:** If the check fails twice, stop, show me the failing lines
> and the ledger rows you used, and wait.

Notes:
- Keep the sheet to one page. Long briefs cost tokens on every run.
- Put the acceptance command last so you can reuse the sheet as a stable
  prefix for many similar tasks.
- "Done" is the check passing, not the agent saying it is done.
