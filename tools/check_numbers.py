#!/usr/bin/env python3
"""dark-factory-starter tools / check_numbers.py - every number in a draft must trace to the source.

Usage:
  python3 check_numbers.py DRAFT SOURCE.csv

Rules:
  - Every number written in the draft must exist in the source CSV.
  - Numbers that appear only in rows marked old (status column = old,
    superseded, outdated, stale or deprecated) do not count.
  - Signed numbers must match: "a decline of 67.4%" (or "fell 67.4%", "down
    67.4%", ...) is checked as -67.4, so it passes only if the source
    records -67.4, not +67.4. A written "-67.4%" is checked as -67.4 too.
  - Dates (2026-11-08, 08/11/2026, "Nov 2026"), times (09:41), list markers
    ("1." at line start) and bare years 1900-2099 are ignored.

Output: one line per number (ok / MISSING with draft line numbers), then
PASS or FAIL. Exit codes: 0 PASS, 1 FAIL, 2 file or usage error.

Python 3 standard library only. Works on macOS, Windows and Linux.
"""
import csv
import re
import sys

NUM_RE = re.compile(r"(?<![\w.])((?:-)\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?)")
MONTHS = (r"january|february|march|april|may|june|july|august|september|"
          r"october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|"
          r"oct|nov|dec")
DATE_RES = [re.compile(p, re.IGNORECASE) for p in (
    r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b",      # 2026-11-08, 2026/11/08
    r"\b\d{4}[-/]\d{1,2}\b",                 # 2026-11
    r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",          # 08/11/2026
    r"\b\d{1,2}:\d{2}(?::\d{2})?\b",         # 09:41 or 09:41:22
    r"\b(?:%s)\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b" % MONTHS,   # Nov 8, 2026
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:%s)\.?\s+\d{4}\b" % MONTHS,     # 8 Nov 2026
)]
DECLINE_RE = re.compile(
    r"\b(decline|declined|declines|decrease|decreased|decreases|fell|fall|"
    r"falls|drop|dropped|drops|down|lower|lowered|lost|loss|reduce|reduced|"
    r"reduction|shrink|shrank|minus|negative|deficit)\b", re.IGNORECASE)
OLD_STATUS = {"old", "superseded", "outdated", "stale", "deprecated"}
OLD_TRUTHY = {"old", "1", "yes", "y", "true"}
CURRENCY = "$€£€"


def normalize(raw):
    """'184,260.50' -> 184260.5 ; '-67.4' -> -67.4."""
    return float(raw.replace(",", "").replace(" ", "").strip())


def extract_numbers(text):
    """Yield (value, line_no, raw) for every checkable number in the draft.

    Decline wording flips a positive number to negative before matching.
    """
    found = []
    for line_no, line in enumerate(text.splitlines(), 1):
        work = re.sub(r"^\s*#{1,6}\s+", " ", line)       # markdown heading
        work = re.sub(r"^\s*\d{1,2}[.)]\s+", " ", work)  # list marker
        for pat in DATE_RES:
            work = pat.sub(" ", work)
        for m in NUM_RE.finditer(work):
            raw = m.group(1)
            value = normalize(raw)
            before = work[m.start() - 1:m.start()]
            after = work[m.end():m.end() + 1]
            is_year = ("." not in raw and after != "%"
                       and before not in CURRENCY
                       and value.is_integer() and 1900 <= value < 2100)
            if is_year:
                continue
            ctx = work[max(0, m.start() - 40):m.end() + 40]
            if value > 0 and DECLINE_RE.search(ctx):
                value = -value
            found.append((value, line_no, raw))
    return found


def load_source(path):
    """Read the source CSV. Returns (values dict, usable cell count)."""
    with open(path, newline="", encoding="utf-8") as fh:
        return load_source_str(fh.read())


def load_source_str(text):
    """Parse source CSV text. Returns (values dict, usable cell count).

    values maps round(value, 6) -> [(row_no, column_name, raw_cell), ...].
    Rows whose status is old (or an 'old' column is truthy) are excluded.
    """
    rows = list(csv.reader(text.splitlines()))
    values = {}
    if not rows:
        return values, 0
    header = [h.strip().lower() for h in rows[0]]
    status_i = header.index("status") if "status" in header else None
    old_i = header.index("old") if "old" in header else None
    usable = 0
    for row_no, row in enumerate(rows[1:], 2):
        if status_i is not None and status_i < len(row):
            if row[status_i].strip().lower() in OLD_STATUS:
                continue
        if old_i is not None and old_i < len(row):
            if row[old_i].strip().lower() in OLD_TRUTHY:
                continue
        for col_no, cell in enumerate(row):
            cleaned = cell.strip().strip("%" + CURRENCY)
            cleaned = cleaned.replace(",", "").replace(" ", "").strip()
            if not cleaned or cleaned == "-":
                continue
            try:
                value = float(cleaned)
            except ValueError:
                continue
            col_name = header[col_no] if col_no < len(header) and header[col_no] \
                else "col%d" % (col_no + 1)
            values.setdefault(round(value, 6), []).append((row_no, col_name, cell.strip()))
            usable += 1
    return values, usable


def check(draft_text, source_values):
    """Returns (hits, misses). hit = (line_no, raw, value, first_source_ref)."""
    hits, misses = [], []
    for value, line_no, raw in extract_numbers(draft_text):
        refs = source_values.get(round(value, 6))
        if refs:
            hits.append((line_no, raw, value, refs[0]))
        else:
            misses.append((line_no, raw, value))
    return hits, misses


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 2:
        print("Usage: python3 check_numbers.py DRAFT SOURCE.csv", file=sys.stderr)
        return 2
    draft_path, source_path = argv
    try:
        with open(draft_path, encoding="utf-8") as fh:
            draft_text = fh.read()
    except OSError as exc:
        print("Cannot read draft: %s" % exc, file=sys.stderr)
        return 2
    try:
        source_values, usable = load_source(source_path)
    except OSError as exc:
        print("Cannot read source: %s" % exc, file=sys.stderr)
        return 2
    print("check_numbers: %s vs %s" % (draft_path, source_path))
    if usable == 0:
        print("FAIL: the source has no usable numeric cells (or every row is "
              "marked old).")
        return 1
    hits, misses = check(draft_text, source_values)
    for line_no, raw, value, ref in hits:
        print("  line %d: %s -> ok (source row %d, %s)"
              % (line_no, raw, ref[0], ref[1]))
    for line_no, raw, value, in misses:
        print("  line %d: %s -> MISSING (not in the source, or only in rows "
              "marked old; sign checked: %.6g)" % (line_no, raw, value))
    if misses:
        lines = ", ".join(str(ln) for ln, _, _ in misses)
        print("FAIL: %d of %d numbers not traceable to the source (lines %s)."
              % (len(misses), len(misses) + len(hits), lines))
        return 1
    if not hits:
        print("PASS: nothing to check (0 numbers found in the draft). "
              "Add the figures you want verified.")
        return 0
    print("PASS: %d numbers checked, every one traceable to the source."
          % len(hits))
    return 0


if __name__ == "__main__":
    sys.exit(main())
