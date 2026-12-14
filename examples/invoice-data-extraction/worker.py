#!/usr/bin/env python3
"""Deterministic example worker (no AI, no network).

Reads the task (an invoice file from inputs/) on stdin and prints the
piece: exactly the four fields it knows, in a fixed order. It echoes only
the fields it extracted - so a source number it did NOT extract (an
unknown field) is missing from the piece, and the gate refuses the piece.
That is the fail mode this example teaches. A real worker is your LLM
command from models.md.
"""
import sys

text = sys.stdin.read()

fields = {}
for line in text.splitlines():
    if line.lower().startswith("# invoice"):
        fields["invoice_id"] = line.split(None, 2)[2].strip()  # "# Invoice <id>"
    elif ":" in line and not line.startswith("#"):
        key, value = line.split(":", 1)
        fields[key.strip().lower()] = value.strip()

required = ["invoice_id", "supplier", "date", "total"]
print("INVOICE EXTRACTED")
for key in required:
    if fields.get(key):
        print("%s: %s" % (key, fields[key]))
missing = [k for k in required if not fields.get(k)]
if missing:
    print("Missing fields: %s - a human is needed." % ", ".join(missing))
