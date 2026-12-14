# acceptance.md - what makes a piece pass

A stranger must be able to answer each rule yes or no, without context.

## Gate (mechanical, runs first)
Checked by `checks.json` before the judge sees anything. Fail = the exact
errors go back to the worker, up to 3 tries.

## Accepted (all must be yes)
- Contains the exact phrase 'WEEKLY SALES REPORT' at the start
- Every number from the source appears in the text
- The notes line from the source is included

## Rejected (any yes = reject)
- Contains the text 'TBD'
- Mentions a number that is not in the source
- Is longer than 300 words

## Excellent (the judge may reward, never demand)
- The first line after the header names the week
- Numbers appear in the same order as the source
- The last line is one clear next step

## Judge
Sees the piece, the source it was made from, and the rules above. It never
sees earlier tries, gate errors or worker notes. ACCEPT or REJECT + one
line why. Unclear verdict counts as REJECT and goes to the human queue.
