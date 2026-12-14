# dark-factory-starter

**What it is:** a starter that turns one repeating task into a checked AI
production line - worker > gate > judge > queue. Python 3 standard library
only. No network calls, no shell, every command runs with a timeout. Mac,
Windows, Linux.

**What you say:** open this folder in any coding agent and say
**"build my factory"**.

**What you get:** a factory built from your answers to a short interview -
your first piece reviewed personally, a status line you understand, and the
next command to run without the agent.

## 15-minute quick start

### Way 1 - with an agent (recommended)

1. Open this folder in any coding agent (Claude Code, Codex CLI, Gemini CLI,
   or another one that reads AGENTS.md).
2. Say: **build my factory**.
3. The agent interviews you - one question at a time, with a suggested
   answer each time, in your own language (Arabic included); file names,
   keys and rule keywords stay in English. Answer, push back, correct it.
4. The agent writes your answers to `my-factory/answers.json` and builds
   the factory with `python3 factory.py init my-factory --answers
   my-factory/answers.json`, runs the demo, then one real piece with you
   watching.
   The rules the agent must follow are in [AGENTS.md](AGENTS.md) - read
   them once; they protect you.

### Way 2 - in the terminal, no agent

```
python3 factory.py demo                  # see the whole flow, no AI needed (2 min)
mkdir my-factory                         # your factory lives in its own folder
python3 factory.py init my-factory       # the interview (saves after every answer)
# tighten my-factory/lines/<name>/checks.json - move your rules into required/forbidden
cd my-factory
echo "your first real input" > input.md
python3 ../factory.py run <name> input.md   # produce one piece ('-' = stdin)
python3 ../factory.py queue                 # what waits for you
python3 ../factory.py approve <id>          # or: reject <id> --reason "..."
python3 ../factory.py status                # pass rate, review level, minutes
```

Full walkthrough with exact commands and what you should see:
[docs/STEP_BY_STEP.md](docs/STEP_BY_STEP.md).

### What the demo actually prints

```
DEMO 1/5 run: worker fails the gate on try 1, sees the errors, passes on try 2
JUDGE ACCEPTED - review. Queued for you: q0001
  ACCEPT - the piece contains the required header and the source numbers.

DEMO 2/5 queue:
  q0001  review  judge accepted; sampled for review at 100%

DEMO 3/5 approve q0001 (human review, 100% level)

DEMO 4/5 red line: the judge would accept, but publish always needs a human
RED LINE (publish). Queued for you: q0001

DEMO 5/5 status:
Line: digest (monthly)

KPIs (today -> target):
  digests per month: 1 -> 1 (not measured yet)

Runs: 2 | gate pass rate: 50% (2/4) | avg retries per run: 1.0
Review level: 100% (streak 1; 50% after 19 more clean accepts)
Accepted: 1 | overturned: 0 | rejected by you: 1
Human minutes used: 10 of 210 per week (30 min/day budget)
Queue: 0 pending

Rule proposals from your rejects:
  2026-12-14 (digest): publish needs me every time

DEMO OK - fail, retry, pass, judge, queue, approve, red line, reject.
The demo ran in a temporary folder and it is deleted now - nothing was written next to this repo.
```

Run it yourself: `python3 factory.py demo`.

## What is a dark factory?

A factory where the lights are off because nobody is inside: work goes in,
checked work comes out, and no person reviews each piece. For your own
tasks, it means an AI worker produces the piece, a mechanical gate checks
it, a judge grades it against rules you wrote, and you only handle what the
system could not decide. Trust is not granted - it is earned piece by
piece, measured, and taken back the moment quality drops.

## The 7-stage ladder

| Stage | You do | AI does | What breaks, so you move up |
|---|---|---|---|
| 1 Chat | ask, copy, paste | answers | it knows nothing about your work |
| 2 Chat + your context | give files, rules, examples | answers in your context | you still move every result by hand |
| 3 One agent | give a task, watch | uses tools, repeats until done | one task at a time, and you watch |
| 4 Many agents | open tasks, review everything | several jobs in parallel | your review is the bottleneck |
| 5 A line (factory) | write the spec and the check, approve the end | worker > gate > judge > stop rule | you still start and approve every job |
| 6 Dark factory | write specs, handle exceptions | spec in, checked result out, nobody reviews each piece | trust, cost, long-lived systems are open problems |
| 7 A company of factories | direction, money, exceptions | owner agent over many factories | not documented publicly yet |

This starter moves you from stage 3-4 to a working **stage 5 line**. It does
not promise stage 6 - that depends on your checks. The full ladder, with the
task sheet and the lean-setup template for each stage: [LADDER.md](LADDER.md).

## Review falls only when it is earned

- Review starts at **100%** - you look at every piece.
- 20 accepted pieces **you reviewed and approved** in a row -> review steps
  down: 100% -> 50% -> 20% -> your target (never below 5%). A judge ACCEPT
  alone counts for nothing; only `approve` moves the streak.
- One overturned piece -> straight back up a level. The ladder is honest in
  both directions.
- Found an auto-accepted piece wrong later? `python3 factory.py overturn
  lines/<line>/out/<file> --reason "..."` - review goes back a level, the
  reason becomes a rule proposal, and the file leaves `out/`.
- The gate never loosens. Review drops because 20 clean approvals earned
  it, not because you got tired.

## What always stays human

**Money, publishing, sending, deleting, contracts.** No answer, setting or
flag can turn these off. Setting `red_lines_disabled` in factory.json makes
`run` refuse outright. Any category you mark in the interview as "always
needs you" queues for you every time, even when the judge says ACCEPT -
and if your interview answers *mention* one of these topics, the category
is added automatically and `init` tells you so.

**A line only writes to its own `out/` folder** (`lines/<name>/out/`) -
nowhere else, no matter what the worker prints. The factory's own
bookkeeping stays inside the factory folder too.

## The tools folder

These tools ship in this repo, all paths fixed and tested:

- `tools/bill_report.py` - where does your AI token bill actually go? Reads
  your own local logs, prints per-model costs and the bill by kind (cache
  reads, cache writes, output, input: USD and share) from
  `tools/prices.json`. Never reads message text, never prints ids or your
  home path.
- `tools/prefix_diff.py` - why did your prompt stop hitting the cache?
- `tools/check_numbers.py` - every number in a draft must trace to the
  source. This is the numbers half of the gate, usable from any script.
- `tools/calculator.html` - offline calculator: what a line costs at list
  prices vs one strong model.
- `tools/templates/TASK.md` - the task sheet that turns one brief into a
  queueable agent job. `tools/templates/LEAN_SETUP.md` - 10 points to cut
  an agent's startup context. `tools/experiment/` - the measured 54-run
  experiment behind the calculator defaults.

## Worker and judge on any model

Example commands for Claude Code, Codex CLI, Gemini CLI and a local model
via Ollama: [models.md](models.md). The judge receives the piece, the
source it was made from, and the acceptance rules - never the worker's
earlier tries, the gate errors or the worker's notes.

## Limits - read this once

- **You start with the lights on.** Review is 100% and should stay there
  until the numbers say otherwise. Anyone promising a dark factory on day
  one is selling you an unreviewed output stream.
- **The starter builds one line.** One repeating task, one worker, one
  judge. A second task is a second line with its own checks.
- **Going dark depends on your checks, not on this code.** The gate is only
  as good as `checks.json`. If your acceptance rules are vague, the tool
  refuses them on purpose. Weak checks = review never falls = you stay
  safely in charge.
- **No income or savings promise.** The calculator works from public list
  prices and one measured experiment (54 runs on 6 small tasks); your
  workload will differ. Measure your own before believing any number.
- Self-correction without an outside check can make answers worse
  (Huang et al., ICLR 2024). That is why the gate and you sit outside the
  loop.
- Sources for the ladder and the experiment: [docs/LADDER.md](docs/LADDER.md)
  and `tools/experiment/RESULTS.md`, both in this repo.

## Layout

    factory.py          CLI (init, run, queue, approve, reject, overturn, status, kpi, gate, demo)
    interview.json      the questions
    factorylib/         interview, gate, runner, autonomy, status, demo, store
    AGENTS.md           the contract a coding agent must follow in this repo
    models.md           worker/judge command examples per CLI
    LADDER.md           the 7-stage ladder (same file as docs/LADDER.md)
    docs/               STEP_BY_STEP.md, SCRIPT_OR_AGENT.md, FINE_TUNE_LATER.md, LADDER.md
    examples/           three finished factories with runnable sample inputs
    tools/              bill_report, prefix_diff, check_numbers, calculator, templates/
    factory.json        your config (written by init)
    lines/<name>/       brief.md, acceptance.md, checks.json, out/
    state.json          autonomy level, counters, proposals
    queue/              one JSON file per pending piece
    log.jsonl           every step, with time, exit code and sha256

    tests/              python3 -m unittest discover -s tests

## License

MIT - see [LICENSE](LICENSE).
