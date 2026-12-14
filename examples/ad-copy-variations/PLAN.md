# PLAN.md

## Day 1
- Read `lines/ad-copy-variations/brief.md` and `lines/ad-copy-variations/acceptance.md`.
- Tighten `lines/ad-copy-variations/checks.json` (add required/forbidden text from your rules).
- Run the first piece: `python3 factory.py run ad-copy-variations <input-file>`.
- Review it in the queue. You are at 100% review - that is the point.

## First week (7 days)
- Goal: 3 variations for the featured product, reviewed by me
- Review every piece. Watch `status`: pass rate and retries.
- 1 pieces/week at 8 min per review = 8 min of your time.

## First month (30 days)
- Goal: 4 weeks of variations, every one reviewed by me
- 20 accepted pieces in a row without an overturn -> review drops to 50%.
- One overturn -> back to 100%. The ladder is honest both ways.

## Day 90
- Goal: Review at 20 percent, no forbidden word published
- Expected review level: 20%. Red lines still need you every time.

## Step types

Every step of the task is one of three kinds (see docs/SCRIPT_OR_AGENT.md
for how to decide, and how a broken script comes back to the agent):

**SCRIPT** - fixed steps, same inputs, same steps, same result. Write it as a
script with a test; the agent repairs it when the world changes.

- Read the product name and price from the sheet
- Fill the 3-variation template
- Copy the notes line from the sheet

**AGENT** - judgment work that may run without you, inside the whitelist and
the access limits:

- draft 3 ad copy variations from the product sheet
- check the price in the copy against the sheet

**HUMAN** - always you, no matter what (the red lines: money, publishing, sending, deleting, contracts (always human; no setting can turn this off)):

- anything the store owner or clients will see
- anything that spends money

## KPIs
- variation sets per week: today 1.0 -> target 1.0
- minutes I spend per set: today 30.0 -> target 8.0
- forbidden words caught by me: today 1.0 -> target 0.0
