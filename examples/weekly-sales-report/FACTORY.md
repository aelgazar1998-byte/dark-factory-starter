# FACTORY.md

One production line: **Weekly sales report** (weekly). Facts come from: the weekly order sheet at inputs/week-YYYY-MM-DD.md.

## Who does what
- Worker: claude-sonnet-5-5 (`PYTHON worker.py`)
- Judge: claude-opus-5-5 (`PYTHON judge.py`)
- The judge sees the piece, the source it was made from, and the acceptance
  rules. It never sees the worker's earlier tries, the gate errors or the
  worker's notes. The gate runs first and is mechanical.

## Earned autonomy
Review starts at **100%**. After 20 accepted pieces in a row that you did not
overturn, review steps down: 100% -> 50% -> 20%. One overturned piece moves it back a
level. It never goes below 5%.

## Red lines (always need a human)
money, publishing, sending, deleting, contracts (always human; no setting can turn this off)

## What the line may write
A line only writes to its own out/ folder: accepted pieces go to
lines/weekly-sales-report/out/ - nowhere else, no matter what the worker prints. The
factory's own bookkeeping (queue/, state.json, log.jsonl) stays inside the
factory folder too. Anything your answers list under "may write" beyond
that is not touched by the starter.

## Access
- May read: inputs/
- May write: lines/weekly-sales-report/out/, queue/

## Commands
- `python3 factory.py init` - run the interview
- `python3 factory.py run <line> <input-file>` - produce one piece
- `python3 factory.py queue` - what waits for you
- `python3 factory.py approve <id>` / `reject <id> --reason "..."`
- `python3 factory.py status` - KPIs, pass rate, autonomy level
- `python3 factory.py kpi "<name>" <value>` - record a KPI measurement

## Stop rule
The worker gets **3** tries. After that the piece comes to you.
