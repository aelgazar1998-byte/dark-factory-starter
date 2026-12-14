# acceptance.md - what makes a piece pass

A stranger must be able to answer each rule yes or no, without context.

## Gate (mechanical, runs first)
Checked by `checks.json` before the judge sees anything. Fail = the exact
errors go back to the worker, up to 3 tries.

## Accepted (all must be yes)
- Contains the exact invoice id from the source
- Contains the invoice total exactly as in the source
- Contains the supplier name exactly as in the source

## Rejected (any yes = reject)
- Contains the text 'DRAFT'
- Mentions a number that is not in the source
- Is longer than 200 words

## Excellent (the judge may reward, never demand)
- Fields appear in the order id supplier date total
- The total line names the currency
- The piece has exactly 4 field lines and nothing else

## Judge
Sees the piece, the source it was made from, and the rules above. It never
sees earlier tries, gate errors or worker notes. ACCEPT or REJECT + one
line why. Unclear verdict counts as REJECT and goes to the human queue.
