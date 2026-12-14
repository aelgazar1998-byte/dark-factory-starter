# Example: weekly sales report (a small tea shop)

A finished factory: the interview answers (`answers.json`) and the files
init generated from them. The worker and judge here are deterministic
stand-ins (`worker.py`, `judge.py` - no AI, no network) so you can watch
the mechanics offline. Your real commands come from `models.md` during the
interview.

## Run it (the piece that passes)

    cd examples/weekly-sales-report
    python3 ../../factory.py run weekly-sales-report inputs/week-2026-11-30.md
    python3 ../../factory.py queue
    python3 ../../factory.py approve q0001
    python3 ../../factory.py status

What you should see: the gate passes (header present, every source number
in the piece), the judge accepts, and at 100% review the piece waits in
the queue for YOU. Approve counts it as accepted piece #1 of the 20
needed before review drops.

## Now break it (the piece that fails its gate)

    python3 ../../factory.py run weekly-sales-report inputs/week-2026-12-07-pending.md
    python3 ../../factory.py queue

The sheet's notes line contains TBD - a forbidden word. The gate sends it
back, the worker repeats the same mistake (it is deterministic), the stop
rule cuts in at 3 tries, and the piece lands in your queue with the exact
errors. Garbage in, nothing published.

## Prove the invented-number check (only_from_source)

    python3 ../../factory.py gate lines/weekly-sales-report/checks.json drafts/invented-forecast.md inputs/week-2026-11-30.md

`drafts/` holds worker outputs. This one invented a forecast nobody
measured: 1720 orders next week, a number that exists nowhere in the
source. The gate refuses it before the judge ever sees the piece:

    GATE FAIL - 1 error(s):
      - line 11: number 1720 is not in the source

## Rebuild from the answers

    python3 ../../factory.py init . --answers answers.json

Note: this regenerates factory.json, FACTORY.md, PLAN.md and the default
(empty) checks.json - it resets your tightened gate. checks.json is the
human-edited file, which is why it is not derived from the answers.
