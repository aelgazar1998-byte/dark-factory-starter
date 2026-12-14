# Example: ad copy variations (a handmade ceramics store)

A finished factory for writing 3 ad copy variations per product. Worker
and judge are deterministic stand-ins (no AI, no network). The lesson of
this example: a compliance rule ("never say guaranteed") belongs in the
gate, where it is enforced mechanically, not in a prompt where it is a
suggestion.

## Run it (passes)

    cd examples/ad-copy-variations
    python3 ../../factory.py run ad-copy-variations inputs/product-tagine.md
    python3 ../../factory.py queue
    python3 ../../factory.py approve q0001

Judge accepts; at 100% review the piece waits for you.

## Break it (fails its gate)

    python3 ../../factory.py run ad-copy-variations inputs/product-tagine-badcopy.md
    python3 ../../factory.py queue

The brief asks for a "guaranteed lowest price" angle - the gate refuses
the piece 3 times (forbidden word) and queues it with the exact errors.
The stop rule means a compliance violation can never retry its way into
the world.

## Prove the invented-number check (only_from_source)

    python3 ../../factory.py gate lines/ad-copy-variations/checks.json drafts/invented-price.md inputs/product-tagine.md

`drafts/` holds worker outputs. This one invented a sale price (149 MAD)
that no source carries. The gate refuses it before the judge ever sees
the piece:

    GATE FAIL - 1 error(s):
      - line 5: number 149 is not in the source

## Rebuild from the answers

    python3 ../../factory.py init . --answers answers.json

Resets the tightened checks.json to the default - see the note in
weekly-sales-report/README.md.
