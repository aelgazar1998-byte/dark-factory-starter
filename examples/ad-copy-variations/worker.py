#!/usr/bin/env python3
"""Deterministic example worker (no AI, no network).

Reads the task (a product sheet from inputs/) on stdin and prints the
piece: three copy variations from a fixed template, the notes line copied,
and the sheet's data-line numbers listed at the end. Only data lines count:
prose numbers are not figures - the gate treats a piece number that is not
in the source as invented. A real worker is your LLM command from
models.md; this one keeps the example offline and stable.
"""
import re
import sys

text = sys.stdin.read()

product = ""
price = ""
notes = ""
NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")
DATA_RE = re.compile(r"^[A-Za-z_][A-Za-z_0-9]*:")  # "key: value" data lines
DATE_RE = re.compile(
    r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b"   # 2026-12-25
    r"|\b\d{4}[-/]\d{1,2}\b"             # 2026-12
    r"|\b\d{1,2}/\d{1,2}/\d{2,4}\b"      # 25/12/2026
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\b")    # 09:41

for line in text.splitlines():
    low = line.lower()
    if low.startswith("# product:"):
        product = line.split(":", 1)[1].strip()
    elif low.startswith("price"):
        price = line.split(":", 1)[1].strip()
    elif low.startswith("notes:"):
        notes = line.split(":", 1)[1].strip()

print("AD COPY VARIATIONS")
print("Product: %s" % product)
print("")
print("1. %s, made by hand. Set your table apart before the next batch "
      "sells out - order yours today." % product)
print("2. One %s, %s MAD. Each piece is painted one at a time, so no two "
      "are alike. Claim yours while stock lasts." % (product, price))
print("3. Cooking for guests? The %s turns Thursday into an occasion. "
      "Pick yours now." % product)
print("")
print("Notes: %s" % (notes if notes else "none"))
print("Source numbers: %s" % ", ".join(NUM_RE.findall(DATE_RE.sub(" ", "\n".join(
    line for line in text.splitlines() if DATA_RE.match(line))))))
