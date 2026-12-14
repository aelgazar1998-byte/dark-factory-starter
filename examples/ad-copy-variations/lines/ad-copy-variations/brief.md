# brief.md - Ad copy variations

Produce one piece for this task: **Ad copy variations** (weekly).

## Facts
Use only facts from: the product sheet at inputs/product-<name>.md.

## Worker
You receive brief.md, then acceptance.md, then the input on stdin - the
input is the last thing. The piece goes to stdout. If the gate rejects
your piece, your previous piece and the exact errors come back to you as
feedback. A line only writes to lines/ad-copy-variations/out/ - never anywhere else.

## Stop rule
You get **3** tries. After that the piece goes to a human.

## Must be true (accepted)
- Contains the exact phrase 'AD COPY VARIATIONS' at the start
- Contains exactly 3 variations numbered 1 2 and 3
- Every number from the source appears in the text

## Must never be true (rejected)
- Contains the word 'guaranteed'
- Mentions a number that is not in the source
- Is longer than 400 words

## Goals (excellent)
- Each variation is 2 sentences or fewer
- One variation names the product price
- Each variation ends with a call to action

## Red lines
money, publishing, sending, deleting, contracts (always human; no setting can turn this off)
