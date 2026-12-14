# FINE_TUNE_LATER.md - usually not, and here is when

## When it is NOT worth it (this is almost always)

Fine-tuning a model on your accepted pieces sounds like the natural next
step after a working line. It usually is not, because:

- **The line already gives you the win.** A cheap worker + a strict gate +
  a judge beats a custom model on almost every repeating task, and a gate
  improves the day you improve the rules - a fine-tune improves only when
  you collect data and retrain again.
- **Your volume is probably too low.** A useful fine-tune wants hundreds to
  thousands of accepted pieces, and your line starts producing dozens. At
  starter volumes the custom model generalizes worse than a good prompt.
- **Prompts are free to change; weights are not.** When the task changes a
  little, you edit `brief.md` and the gate. A fine-tuned model needs a new
  dataset, a new run, and a new evaluation every time.
- **The gate is the moat, not the model.** Everything that makes this
  starter safe (checks.json, judge rules, stop rule, red lines) lives
  outside the model. Fine-tuning moves quality inside the model, where you
  cannot inspect it per piece.
- Fine-tuned models still hallucinate. Nothing about training on your data
  removes the need for the gate and the judge.

## When it IS worth it

All of these, together:

1. **Volume:** 500+ accepted pieces from the line, still growing.
2. **Stability:** 3+ months with a pass rate above ~90% and review at its
   target - the task has stopped changing shape.
3. **A worker you can rerun:** your worker model's API allows fine-tuning,
   and the cost per piece matters at your volume (do the math with
   `tools/calculator.html` first).
4. **A stubborn gap the gate cannot close:** style or domain convention the
   gate keeps rejecting, where each prompt fix helps one case and breaks
   another.
5. **You can afford the evaluation:** a held-out test set (below) you trust
   enough to swap the worker on.

If you cannot tick all five, the answer is: better brief, better checks,
better examples in the prompt. Re-read this page in six months.

## How to export accepted pieces as a training set

The line already logs what you need: every accepted piece, the input it
came from, and your approve/overturn decisions in `state.json` and
`log.jsonl`. Export **only accepted pieces you personally approved** - the
streak pieces, not the ones that squeaked through.

```
# sketch - adapt to your layout; run it in a copy, not the live factory
python3 - << 'PY'
import json, os
with open("log.jsonl", encoding="utf-8") as f:
    log = [json.loads(line) for line in f]
# walk the log for accepted pieces + their source inputs, write pairs:
# {"prompt": <task + source>, "completion": <accepted piece>}
PY
```

Split rules that keep the evaluation honest:

- **Separate test set, cut BEFORE training.** Take the newest 10-15% of
  accepted pieces out first and never train on them. The test set answers
  "does the new model beat the current prompt+gate on work it has never
  seen", which is the only question that matters.
- **Test set includes your rejects.** Add pieces you overturned and gate
  failures - the model must score badly on them or your evaluation lies.
- **Private data removed.** Client names, invoice numbers, phone numbers,
  real addresses, anything from `may_read` paths you would not publish:
  replace with placeholders before export. The training file leaves your
  machine; treat it like a published document. Run the same private-data
  scan mindset our tests use: grep the export for names and numbers you
  know, and read a sample line by line.
- **Keep the gate even after fine-tuning.** The new model becomes the
  worker; the gate, judge, stop rule and red lines stay exactly as they
  are. A fine-tune never earns review - only the same streak ladder does.
- **Roll back is a feature.** Keep the old worker command in a comment;
  if the new worker's gate pass rate drops, you swap one line back and
  you are safe again.

## The one-line version

Fine-tune when the line has produced more good data than your prompts can
carry, never before - and even then, the gate stays.
