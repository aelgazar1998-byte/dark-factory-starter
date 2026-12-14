# acceptance.md - what makes a piece pass

A stranger must be able to answer each rule yes or no, without context.

## Gate (mechanical, runs first)
Checked by `checks.json` before the judge sees anything. Fail = the exact
errors go back to the worker, up to 3 tries.

## Accepted (all must be yes)
- Contains the exact phrase 'AD COPY VARIATIONS' at the start
- Contains exactly 3 variations numbered 1 2 and 3
- Every number from the source appears in the text

## Rejected (any yes = reject)
- Contains the word 'guaranteed'
- Mentions a number that is not in the source
- Is longer than 400 words

## Excellent (the judge may reward, never demand)
- Each variation is 2 sentences or fewer
- One variation names the product price
- Each variation ends with a call to action

## Judge
Sees the piece, the source it was made from, and the rules above. It never
sees earlier tries, gate errors or worker notes. ACCEPT or REJECT + one
line why. Unclear verdict counts as REJECT and goes to the human queue.
