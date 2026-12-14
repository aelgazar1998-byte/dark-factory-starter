# brief.md - Invoice data extraction

Produce one piece for this task: **Invoice data extraction** (many times a day).

## Facts
Use only facts from: the invoice file at inputs/invoice-<id>.md.

## Worker
You receive brief.md, then acceptance.md, then the input on stdin - the
input is the last thing. The piece goes to stdout. If the gate rejects
your piece, your previous piece and the exact errors come back to you as
feedback. A line only writes to lines/invoice-data-extraction/out/ - never anywhere else.

## Stop rule
You get **3** tries. After that the piece goes to a human.

## Must be true (accepted)
- Contains the exact invoice id from the source
- Contains the invoice total exactly as in the source
- Contains the supplier name exactly as in the source

## Must never be true (rejected)
- Contains the text 'DRAFT'
- Mentions a number that is not in the source
- Is longer than 200 words

## Goals (excellent)
- Fields appear in the order id supplier date total
- The total line names the currency
- The piece has exactly 4 field lines and nothing else

## Red lines
money, publishing, sending, deleting, contracts (always human; no setting can turn this off)
