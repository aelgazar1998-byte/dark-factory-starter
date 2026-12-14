# Experiment results: same work, lower list-price cost (54 runs)

Measured 2026-12-14. Every dollar figure is a **list-price equivalent** from
public API prices (`prices.json`), not money paid. No message contents were
stored, only token counts. Machine details are deliberately omitted; what
matters is the design and the sizes.

## Design

6 small tasks x 3 repetitions x 3 arms = 54 runs. Acceptance was decided by
hidden mechanical checks written before the runs, not by the models.

- **Arm 1 - full setup (strong model, heavy context):** one strong model
  with the full working setup (many tool integrations, skills, long
  standing context) and no automatic checker.
- **Arm 2 - lean context (same strong model, small context):** the same
  model, no tool integrations, no skills, short instructions. Arm 2 was
  added after seeing arms 1 and 3, to separate context size from model
  choice.
- **Arm 3 - the line (plan > worker > gate > review):** the strong model
  writes a short checklist, a cheap model does the work behind a mechanical
  gate (up to 2 retries), the strong model reviews the result. Planning and
  review are charged in full to every run.

## Results

| | Arm 1 full setup | Arm 2 lean context | Arm 3 the line |
|---|---|---|---|
| accepted (hidden checks), of 18 | 15 | 15 | 14 first / 15 final (1 retry) |
| list-price cost per run | $1.081 | $0.223 | $0.125 |
| cost per accepted task | $1.297 | $0.268 | $0.149 |
| mean wall time per run | 28 s | 22 s | 136 s |
| biggest cost item | startup cache write $1.015 (126,868 tokens) | startup cache write $0.165 (20,581 tokens) | plan $0.067 / worker $0.015 / review $0.043 |

Full numbers per arm and per task: `results.json` (this folder).

## What explains the difference

- Arm 1 -> Arm 2 (same model, only context removed): **4.8x cheaper, same
  acceptance.** Most of the saving is the context you load, before any
  routing to a cheaper model.
- Arm 2 -> Arm 3 (cheap worker, gate, planner, reviewer): a further 1.8x.
- In Arm 3, 88% of the cost is still the strong model (plan + review); the
  cheap worker is 12%.

## The grader fault (Task 4)

Task 4 failed its hidden check in every run, in all three arms. The fault
was in the grader, not in the answers: the grader's allowed-number list
stored a negative growth figure as `-67.4`, but its number scanner dropped
the sign, so correctly quoting "a decline of 67.4%" failed the check. Every
run passed 12 of 13 checks; only that one failed. Some runs also quoted
derived figures (per-head revenue, region subtotals) that a strict reading
of "must come from the sources" rejects. The gate in Arm 3 did not catch it
(it does not check commentary numbers) and the review step missed it too.
The grader was not edited or rescored after the fact. Excluding Task 4, all
three arms accepted 15 of 15. This is why `check_numbers.py` in this repo
matches signed values and decline wording explicitly.

## What we can say

- In a 6-task test with hidden checks, all three arms accepted the same 15
  of 18 runs; list-price cost per run was $1.08 (full setup), $0.22 (lean
  context), $0.12 (the line).
- Most of the difference between the full setup and the lean setup is the
  ~127k-token startup cache write, which lean context removes without
  changing the model.

## Limits

- 6 small tasks, 3 repetitions, one day, one machine. The tasks are small
  and short, so the fixed startup cost weighs more than it would in a long
  session.
- List-price equivalents, not money paid.
- The planner call is charged to every Arm 3 run; in practice it is reused
  across many runs.
- Arm 3 is slower (136 s vs 22-28 s) because of the extra steps.
- The scored runs were sequential, not concurrent.
- Arm 1 is a heavy setup, not a typical one. Arm 2 was added after seeing
  the other two arms.
- The review step was advisory and unreliable (one false failure on a
  passing run, and it missed the Task 4 grader fault).
- Any routing counterfactual assumes the cheaper model would need the same
  tokens; that is an assumption, not a measurement.
- Quality was equal here, not better. This is not a guarantee for other
  workloads, and nothing here is a savings promise.
