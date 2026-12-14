# PLAN.md

## Day 1
- Read `lines/invoice-data-extraction/brief.md` and `lines/invoice-data-extraction/acceptance.md`.
- Tighten `lines/invoice-data-extraction/checks.json` (add required/forbidden text from your rules).
- Run the first piece: `python3 factory.py run invoice-data-extraction <input-file>`.
- Review it in the queue. You are at 100% review - that is the point.

## First week (7 days)
- Goal: Every invoice this week extracted and reviewed by me
- Review every piece. Watch `status`: pass rate and retries.
- 15 pieces/week at 3 min per review = 45 min of your time.

## First month (30 days)
- Goal: Extraction takes under 3 minutes of my time per invoice
- 20 accepted pieces in a row without an overturn -> review drops to 50%.
- One overturn -> back to 100%. The ladder is honest both ways.

## Day 90
- Goal: Review at 25 percent, zero wrong totals in the ledger
- Expected review level: 25%. Red lines still need you every time.

## Step types

Every step of the task is one of three kinds (see docs/SCRIPT_OR_AGENT.md
for how to decide, and how a broken script comes back to the agent):

**SCRIPT** - fixed steps, same inputs, same steps, same result. Write it as a
script with a test; the agent repairs it when the world changes.

- Read invoice id supplier date and total from the file
- Write the 4 fields in the fixed order
- Stop if a field is missing

**AGENT** - judgment work that may run without you, inside the whitelist and
the access limits:

- extract the 4 fields from a supplier invoice
- check the total against the invoice file

**HUMAN** - always you, no matter what (the red lines: money, publishing, sending, deleting, contracts (always human; no setting can turn this off)):

- anything that enters the ledger
- anything that spends money

## KPIs
- invoices per week: today 15.0 -> target 15.0
- minutes I spend per invoice: today 6.0 -> target 3.0
- wrong totals per month: today 1.0 -> target 0.0
