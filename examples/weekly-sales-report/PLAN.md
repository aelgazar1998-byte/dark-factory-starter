# PLAN.md

## Day 1
- Read `lines/weekly-sales-report/brief.md` and `lines/weekly-sales-report/acceptance.md`.
- Tighten `lines/weekly-sales-report/checks.json` (add required/forbidden text from your rules).
- Run the first piece: `python3 factory.py run weekly-sales-report <input-file>`.
- Review it in the queue. You are at 100% review - that is the point.

## First week (7 days)
- Goal: The report for last week produced and reviewed by me
- Review every piece. Watch `status`: pass rate and retries.
- 1 pieces/week at 10 min per review = 10 min of your time.

## First month (30 days)
- Goal: Four reports produced, every one reviewed by me
- 20 accepted pieces in a row without an overturn -> review drops to 50%.
- One overturn -> back to 100%. The ladder is honest both ways.

## Day 90
- Goal: Review at 20 percent, reports correct four weeks in a row
- Expected review level: 20%. Red lines still need you every time.

## Step types

Every step of the task is one of three kinds (see docs/SCRIPT_OR_AGENT.md
for how to decide, and how a broken script comes back to the agent):

**SCRIPT** - fixed steps, same inputs, same steps, same result. Write it as a
script with a test; the agent repairs it when the world changes.

- Pull the week's numbers from the order sheet
- Put the numbers into the report template
- List every number from the source at the end

**AGENT** - judgment work that may run without you, inside the whitelist and
the access limits:

- draft the weekly sales report from the order sheet
- check every number against the order sheet

**HUMAN** - always you, no matter what (the red lines: money, publishing, sending, deleting, contracts (always human; no setting can turn this off)):

- anything the shop owner or clients will see
- anything that spends money

## KPIs
- reports per week: today 1.0 -> target 1.0
- minutes I spend per report: today 45.0 -> target 10.0
- number errors per report: today 2.0 -> target 0.0
