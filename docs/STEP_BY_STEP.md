# STEP_BY_STEP.md - day 1, week 1, month 1, month 3

Each stage: what to do, the command, how you know it is done, and when to
go back. `<name>` is your line's name (init prints it; also the folder
under `lines/`).

## Day 1 - one line, one piece, your eyes on it

**Do:** (from the starter repo folder; your factory lives in its own
subfolder, so the starter stays clean)

```
python3 factory.py demo                  # 2 minutes: watch the mechanics
mkdir my-factory
python3 factory.py init my-factory       # the interview (~15 minutes, resumable)
# TEST the worker and judge commands by hand first - see the two echo
# commands at the end of models.md. A wrong command does not crash the
# line; it quietly queues pieces with "worker exited with code 127".
# tighten my-factory/lines/<name>/checks.json with your rules (see below)
cd my-factory
echo "your first real input" > input1.md
python3 ../factory.py run <name> input1.md
python3 ../factory.py queue              # the piece waits here
python3 ../factory.py approve <id>       # after YOU have read it
python3 ../factory.py status
```

**Tighten checks.json** (the 10 minutes that decide everything): take your
3 accepted rules and 3 rejected rules and move the mechanical ones into
`checks.json` - quoted phrases into `required` / `forbidden`, word limits
into `length.min/max`. Keep `numbers.from_source` true (every source
number appears) and `numbers.only_from_source` true (every piece number
exists in the source - new lines default to both); numbers the piece may
use without a source (a date, a count) go in `numbers.allowed`. Rules the
gate cannot check stay with the judge in `acceptance.md`. Test a draft
against your checks without running the worker:
`python3 factory.py gate <checks.json> <piece-file> <source-file>` - an
invented number comes back as "number X is not in the source".

**Done when:** one piece exists in `lines/<name>/out/` or the queue, you
personally read it before approving, and `status` shows 1 run.

**Go back if:** the gate keeps failing for reasons that are actually rules
- then the rule was mechanical all along; move it into checks.json. If the
piece is bad and the gate passed, your checks are too weak - add the miss
as a new `required`/`forbidden` entry and run another piece. Do not weaken
checks to pass bad work.

## Week 1 - volume through the gate, review every piece

**Do:** feed the line every real occurrence of the task (your interview
answer: pieces per week). Review each piece in the queue. When you reject,
always give the reason - it is saved as a rule proposal:

```
python3 factory.py reject <id> --reason "the June figure was superseded"
python3 factory.py status
```

Turn repeated rejection reasons into new gate entries (with yourself
deciding, not under time pressure).

**Done when:** 4+ pieces have gone through, every one reviewed by you,
`status` shows your real pass rate and 0 overturns - or a handful, which is
information, not failure.

**Go back if:** pass rate is under ~60% - the checks and the worker do not
share an understanding of the task. Re-read `lines/<name>/brief.md` and
make the worker's instructions as literal as your checks. Do not drop
review; you are at 100% by design.

## Month 1 - the ladder starts moving, or it does not

**Do:** nothing new. This is the point: 20 pieces you reviewed and approved
in a row (a judge ACCEPT alone counts for nothing; only `approve` moves the
streak) and review steps to 50% on its own. One overturn and it goes
back up a level - that is the system being honest, not broken.

```
python3 factory.py status        # review level, streak, minutes used
```

**Done when:** review has stepped down once (50%), or 4 weeks of pieces at
100% with a pass rate that says it should not - both are real results.

**Go back if:** you overturned a piece that the gate *should* have caught:
again, add the miss to checks.json. If review dropped and you now feel
uneasy, that is data too - reject what you would have caught and the
ladder walks itself back up.

## Month 3 - decide with numbers, not vibes

**Do:** compare `status` KPIs against your interview targets (today ->
target). Record real measurements as they happen:
`python3 factory.py kpi "<name>" <value>` - a KPI nobody measured shows
"not measured yet", never a made-up number. Then pick exactly one:

- **Keep at 100-50% review** - fine. A line that halves your minutes per
  piece is a win even if it never goes darker.
- **Add a second line** - `mkdir second-factory && python3 factory.py
  init second-factory`; one line, one job, own checks.
- **Push toward your target review %** - only if 60+ accepted pieces and 0
  uncaught failures in the last month. The gate never loosens; only the
  streak moves review.

Found an auto-accepted piece wrong later? `python3 factory.py overturn
lines/<line>/out/<file> --reason "..."` - review goes back a level, the
reason becomes a rule proposal, and the file leaves `out/`.

**Done when:** you can state, from `status` numbers: pieces produced,
pass rate, minutes of yours spent, failures that reached you. Those four
numbers are the whole business case.

**Go back if:** any failure reached a client or a number was wrong in
public - review goes to 100% (overturn does this automatically), checks
gain the missing rule, and the streak starts over. The ladder taking a
level back is the cost of the failure; the new gate entry is the fix.

## When to stop

If after a month the task changes more than it repeats, this is not a
factory job - it is agent work. See docs/SCRIPT_OR_AGENT.md for the line
between them, and close the line with a clear conscience.
