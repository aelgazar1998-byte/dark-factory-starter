# Example: invoice data extraction (cafe bookkeeping)

A finished factory for extracting 4 fields from supplier invoices. Worker
and judge are deterministic stand-ins (no AI, no network). The lesson of
this example: the source-numbers check catches the field the extractor
skipped - before a wrong total reaches your ledger.

## Run it (passes)

    cd examples/invoice-data-extraction
    python3 ../../factory.py run invoice-data-extraction inputs/invoice-AC-2026-0117.md
    python3 ../../factory.py queue
    python3 ../../factory.py approve q0001

The gate verifies the 4 field labels are present and every number in the
invoice reappears in the extraction.

## Break it (fails its gate)

    python3 ../../factory.py run invoice-data-extraction inputs/invoice-AC-2026-0121-discount.md
    python3 ../../factory.py queue

This invoice carries an early-payment discount of 214 - a field the
extractor does not know. The gate refuses: "number from source missing in
piece: 214". A human reads the queue, adds the field to the worker, and
the line continues. This is exactly how a wrong ledger entry gets stopped.

## Prove the invented-number check (only_from_source)

    python3 ../../factory.py gate lines/invoice-data-extraction/checks.json drafts/invented-discount.md inputs/invoice-AC-2026-0117.md

`drafts/` holds worker outputs. This one invented an early-payment
discount of 320 that the invoice does not carry. The gate refuses it
before the judge ever sees the piece:

    GATE FAIL - 1 error(s):
      - line 6: number 320 is not in the source

## Rebuild from the answers

    python3 ../../factory.py init . --answers answers.json

Resets the tightened checks.json to the default - see the note in
weekly-sales-report/README.md.
