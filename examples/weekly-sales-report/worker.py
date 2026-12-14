#!/usr/bin/env python3
"""Deterministic example worker (no AI, no network).

Reads the task (an input sheet from inputs/) on stdin and prints the piece:
the report template filled from the sheet, the notes line copied, and the
numbers from the sheet's data lines listed at the end (that is what makes
the gate's number checks pass on a clean sheet). Only data lines count:
prose numbers and dates are not figures - the gate treats a piece number
that is not in the source as invented. A real worker is your LLM command
from models.md; this one exists so the example runs offline and
reproducibly.
"""
import re
import sys

text = sys.stdin.read()

week = ""
notes = ""
NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")
DATA_RE = re.compile(r"^[A-Za-z_][A-Za-z_0-9]*:")  # "key: value" data lines
DATE_RE = re.compile(
    r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b"   # 2026-11-30
    r"|\b\d{4}[-/]\d{1,2}\b"             # 2026-11
    r"|\b\d{1,2}/\d{1,2}/\d{2,4}\b"      # 30/11/2026
    r"|\b\d{1,2}:\d{2}(?::\d{2})?\b")    # 09:41

for line in text.splitlines():
    low = line.lower()
    if low.startswith("# week"):
        week = line.lstrip("# ").strip()
    elif low.startswith("notes:"):
        notes = line.split(":", 1)[1].strip()

print("WEEKLY SALES REPORT")
print("Week: %s" % week)
print("")
for line in text.splitlines():
    if DATA_RE.match(line) and not line.lower().startswith("notes"):
        key, value = line.split(":", 1)
        if value.strip() and any(ch.isdigit() for ch in value):
            print("%s: %s" % (key.strip().replace("_", " ").capitalize(), value.strip()))
print("")
print("Notes: %s" % (notes if notes else "none"))
print("")
print("Source numbers: %s" % ", ".join(NUM_RE.findall(DATE_RE.sub(" ", "\n".join(
    line for line in text.splitlines() if DATA_RE.match(line))))))
print("Next step: confirm the numbers, then file the report.")
