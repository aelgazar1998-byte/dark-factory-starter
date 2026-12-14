# brief.md - Weekly sales report

Produce one piece for this task: **Weekly sales report** (weekly).

## Facts
Use only facts from: the weekly order sheet at inputs/week-YYYY-MM-DD.md.

## Worker
You receive brief.md, then acceptance.md, then the input on stdin - the
input is the last thing. The piece goes to stdout. If the gate rejects
your piece, your previous piece and the exact errors come back to you as
feedback. A line only writes to lines/weekly-sales-report/out/ - never anywhere else.

## Stop rule
You get **3** tries. After that the piece goes to a human.

## Must be true (accepted)
- Contains the exact phrase 'WEEKLY SALES REPORT' at the start
- Every number from the source appears in the text
- The notes line from the source is included

## Must never be true (rejected)
- Contains the text 'TBD'
- Mentions a number that is not in the source
- Is longer than 300 words

## Goals (excellent)
- The first line after the header names the week
- Numbers appear in the same order as the source
- The last line is one clear next step

## Red lines
money, publishing, sending, deleting, contracts (always human; no setting can turn this off)
