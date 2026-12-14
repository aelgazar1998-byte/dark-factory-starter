# SCRIPT_OR_AGENT.md - script, agent, or human?

The interview asks which steps of your task never change. PLAN.md marks
every step **SCRIPT**, **AGENT** or **HUMAN**. This is how to decide, and
how the three stay in repair over time.

## The decision table

| Question about the step | SCRIPT | AGENT | HUMAN |
|---|---|---|---|
| Same inputs -> same steps -> same result, every time? | yes | mostly | - |
| Needs judgment ("is this draft persuasive?")? | no | yes | - |
| A stranger could check the result yes/no without context? | yes (the test) | yes (the gate/judge) | - |
| Wrong output costs money, reputation, or is irreversible? | - | - | yes |
| Does the world change under it (file formats, sites, schemas)? | rarely | sometimes | - |
| Failure is loud and cheap to catch? | yes (test fails) | yes (gate/judge) | - |

Rules of thumb:

- **Fixed steps = SCRIPT** - pull numbers from a sheet, fill a template,
  rename files, sum columns. Write them as small scripts with a test.
- **Judgment steps = AGENT** - write the draft, summarize, extract
  structured data from messy text, phrase the reply. The line wraps these:
  worker > gate > judge > stop rule.
- **Money, publishing, sending, deleting, contracts = HUMAN, always.**
  These are the red lines; no script or agent may ever do them.
- Most real lines are **both**: a script fetches and shapes the inputs, an
  agent produces the piece, a script checks the numbers, a human approves.
  Marking the steps is how you see which part to improve.

## The loop: script breaks -> agent writes -> world changes -> agent repairs

Scripts rot. That is expected, not a defect. The working cycle:

1. **It breaks again and again.** A step you do by hand keeps annoying you,
   or keeps being done slightly differently each time.
2. **The agent writes a script with a test.** One script for the fixed
   step, one test that feeds a known input and asserts the exact output.
   The test is what makes the script trustworthy enough to run without
   you. No test, no script - it stays manual.
3. **The script runs** - on every occurrence of the task, faster and more
   uniformly than you.
4. **It fails loudly when the world changes.** The sheet adds a column, the
   site moves a table, the schema renames a field - and the test (or the
   gate, if the script is inside the line) exits non-zero instead of
   producing quiet garbage. Fail loudly on purpose: assert on things you
   expect, never "skip if missing".
5. **The agent repairs it.** Hand the failing test to your coding agent.
   The test pins the bug; the agent's job is to make it pass again without
   breaking the older assertions. You review the diff, not the world.

This loop is why the agent's work compounds instead of repeating: every
step that stabilizes becomes a tested script; the agent's attention moves
to the steps that still need judgment.

## Where this fits the factory

- Scripts that belong to the line's *inputs*: run them before
  `factory.py run`; the line sees only their output.
- Scripts that belong to the line's *checks*: wire them as the custom
  check in `checks.json` (`"custom": {"command": ["python3", "check.py"]}`,
  reads the piece on stdin, exit 0 = pass).
- `tools/check_numbers.py` is a ready-made custom check: every number in
  the piece must trace to the source.

## When NOT to script

- Fewer than ~5 occurrences ever - the test costs more than the steps.
- The step changes shape each time - that is judgment; script the parts
  around it instead.
- You cannot write the test - you do not understand the step well enough
  to automate it. Keep it HUMAN until you can state the expected output
  exactly.
