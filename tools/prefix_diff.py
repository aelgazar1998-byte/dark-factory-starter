#!/usr/bin/env python3
"""dark-factory-starter tools / prefix_diff.py - why did my prompt stop hitting the cache?

Compares two saved prompt files and reports:
  - the first character position where they differ (line and column),
  - roughly how many tokens come after that point (chars/4 heuristic),
  - the likely cause: a date or time stamp, an id/hash/token, a reordered
    line, appended content, or changed wording.

Many AI tools reuse a cached prefix only up to the first difference, so one
timestamp in the middle silently re-prices everything after it.

Usage:
  python3 prefix_diff.py FILE_A FILE_B

Exit codes: 0 compared ok (identical or different), 2 file error.
Python 3 standard library only. Works on macOS, Windows and Linux.
"""
import argparse
import os
import re
import sys

DATE_RE = re.compile(
    r"\b(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}:\d{2}(?::\d{2})?|\d{1,2}/\d{1,2}/\d{2,4}"
    r"|(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2},? \d{4})\b",
    re.IGNORECASE)
ID_RE = re.compile(r"([0-9a-f]{8,}|[a-z]{1,8}[-_][A-Za-z0-9_-]{12,})", re.IGNORECASE)


def read_file(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def first_diff_index(a, b):
    """Index of the first differing character (len of common prefix)."""
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


def line_col(text, pos):
    """1-based (line, column) of character position pos in text."""
    line = text.count("\n", 0, pos) + 1
    nl = text.rfind("\n", 0, pos)
    col = pos - nl
    return line, col


def snippet(text, pos, span=26):
    """Short human context around the divergence: ...before|after..."""
    start = max(0, pos - span)
    end = min(len(text), pos + span)
    part = text[start:end].replace("\n", "\\n")
    return ("..." if start > 0 else "") + part + ("..." if end < len(text) else "")


def guess_cause(a, b, i):
    """Best guess at why two prompts diverge at index i."""
    region = a[i:i + 90] + " " + b[i:i + 90]
    if DATE_RE.search(region):
        return "a date or time stamp"
    if ID_RE.search(region):
        return "an id, hash or session token"
    # Reordered line: the differing line from B exists a few lines around in A.
    b_lines = b.splitlines()
    b_idx = b.count("\n", 0, min(i, len(b)))
    if b_idx < len(b_lines):
        target = b_lines[b_idx].strip()
        if target:
            a_lines = a.splitlines()
            a_idx = a.count("\n", 0, i)
            window = range(max(0, a_idx - 3), min(len(a_lines), a_idx + 4))
            if any(a_lines[j].strip() == target for j in window):
                return "a reordered (moved) line"
    if a.startswith(b) or b.startswith(a):
        return "one file has extra content appended"
    return "changed wording or content"


def analyze(a_text, b_text):
    i = first_diff_index(a_text, b_text)
    result = {"pos": i, "identical": i == len(a_text) == len(b_text)}
    if result["identical"]:
        return result
    result["line_a"], result["col_a"] = line_col(a_text, i)
    result["line_b"], result["col_b"] = line_col(b_text, i)
    result["tokens_a"] = (len(a_text) - i) // 4
    result["tokens_b"] = (len(b_text) - i) // 4
    result["snippet_a"] = snippet(a_text, i)
    result["snippet_b"] = snippet(b_text, i)
    result["cause"] = guess_cause(a_text, b_text, i)
    return result


def fmt(path_a, path_b, a_text, b_text, r):
    lines = []
    lines.append("A: %s (%d chars)" % (path_a, len(a_text)))
    lines.append("B: %s (%d chars)" % (path_b, len(b_text)))
    if r["identical"]:
        lines.append("Files are identical: the whole prompt shares one cache prefix.")
        return "\n".join(lines)
    lines.append("First difference at character %d -> A line %d col %d, B line %d col %d"
                 % (r["pos"], r["line_a"], r["col_a"], r["line_b"], r["col_b"]))
    lines.append("  A: %s" % r["snippet_a"])
    lines.append("  B: %s" % r["snippet_b"])
    lines.append("Likely cause: %s." % r["cause"])
    lines.append("After that point A has about %d tokens and B about %d tokens "
                 "(chars/4 estimate) that lose the shared cache prefix."
                 % (r["tokens_a"], r["tokens_b"]))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Find where two saved prompts diverge and why.")
    parser.add_argument("a", help="first saved prompt file")
    parser.add_argument("b", help="second saved prompt file")
    args = parser.parse_args(argv)
    try:
        a_text = read_file(args.a)
        b_text = read_file(args.b)
    except OSError as exc:
        print("Cannot read input: %s" % exc, file=sys.stderr)
        return 2
    print(fmt(args.a, args.b, a_text, b_text, analyze(a_text, b_text)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
