"""The gate: mechanical checks on a piece, before any judge sees it.

checks.json shape:
{
  "required":  ["text that must appear"],
  "forbidden": ["text that must not appear"],
  "length":    {"min": 1, "max": 20000},
  "numbers":   {"from_source": true,       # every source number appears in the piece
                "only_from_source": true,  # every piece number exists in the source
                "min_count": null,
                "allowed": []},            # numbers allowed without a source
  "custom":    {"command": ["python3", "check.py"], "timeout": 30}
}
Text checks are case-insensitive substrings. Numbers are compared as whole
values, never as substrings: 25 does not match 1250. Thousands (1,250),
decimals (12.5, 12,5) and a trailing % are recognised, and decline wording
turns the sign: "a decline of 67.4%" is checked as -67.4, so it only
matches a source that records -67.4, not +67.4. Dates (2026-12-14),
times (09:41), list markers and bare years are ignored. Numbers that may
appear without a source (a date, a count) go in "allowed".
`only_from_source` is the default for new lines; failures name the number
and the line of the piece it sits on.
A custom check reads the piece on stdin; exit 0 passes.
"""
import re
import subprocess

THOUSANDS_RE = re.compile(r"-?\d{1,3}(,\d{3})+$")
NUM_RE = re.compile(r"(?<![\w.])((?:-)\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?)")
MONTHS = (r"january|february|march|april|may|june|july|august|september|"
          r"october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|"
          r"oct|nov|dec")
DATE_RES = [re.compile(p, re.IGNORECASE) for p in (
    r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b",      # 2026-12-14, 2026/12/14
    r"\b\d{4}[-/]\d{1,2}\b",                 # 2026-12
    r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",          # 14/12/2026
    r"\b\d{1,2}:\d{2}(?::\d{2})?\b",         # 09:41 or 09:41:22
    r"\b(?:%s)\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b" % MONTHS,
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:%s)\.?\s+\d{4}\b" % MONTHS,
)]
DECLINE_RE = re.compile(
    r"\b(decline|declined|declines|decrease|decreased|decreases|fell|fall|"
    r"falls|drop|dropped|drops|down|lower|lowered|lost|loss|reduce|reduced|"
    r"reduction|shrink|shrank|minus|negative|deficit)\b", re.IGNORECASE)
CURRENCY = "$€£"


def normalize_number(tok):
    if THOUSANDS_RE.match(tok):
        tok = tok.replace(",", "")  # 1,250 -> 1250
    else:
        tok = tok.replace(",", ".")  # 12,5 -> 12.5
    try:
        value = float(tok)
    except ValueError:
        return tok
    if value == int(value):
        return str(int(value))
    return ("%f" % value).rstrip("0").rstrip(".")


def numbers_in(text):
    return [normalize_number(t) for t in NUM_RE.findall(text)]


def fmt_number(value):
    """42.0 -> '42', -67.4 -> '-67.4': for error messages."""
    return "%g" % value


def _strip_dates(line):
    """Remove markdown markers, list markers and dates so their digits never count."""
    work = re.sub(r"^\s*#{1,6}\s+", " ", line)
    work = re.sub(r"^\s*\d{1,2}[.)]\s+", " ", work)
    for pat in DATE_RES:
        work = pat.sub(" ", work)
    return work


SENT_PUNCT = re.compile(r"[;:,.!?—–|]")


def _signed(value, work, start, end):
    """Decline wording flips a positive number's sign: 'a decline of 67.4%'
    checks as -67.4, so it only matches a source that records -67.4.

    The wording must sit right before the number ('fell 1250') or right
    after it ('12.5% decline'), and must not be cut off by punctuation -
    so 'revenue 1250, a decline of prices' does not flip the 1250.
    """
    if value <= 0:
        return value
    left = work[max(0, start - 30):start]
    m = DECLINE_RE.search(left)
    if m and not SENT_PUNCT.search(left[m.end():]):
        return -value
    right = work[end:end + 9]
    m2 = DECLINE_RE.search(right)
    if m2 and m2.start() <= 3 and not SENT_PUNCT.search(right[:m2.start()]):
        return -value
    return value


def iter_numbers(text):
    """(value, line_no, raw) for every checkable number in a text.

    Dates, times, list markers and bare years (1900-2099) are skipped.
    Decline wording flips the sign (see _signed).
    """
    found = []
    for line_no, line in enumerate(text.splitlines(), 1):
        work = _strip_dates(line)
        for m in NUM_RE.finditer(work):
            raw = m.group(1)
            end = m.end()
            while raw.endswith(","):  # '1250,' in 'revenue 1250, decline of'
                raw = raw[:-1]
                end -= 1
            if not raw or raw == "-":
                continue
            try:
                value = float(normalize_number(raw))
            except ValueError:
                continue
            after = work[m.end():m.end() + 1]
            before = work[m.start() - 1:m.start()]
            is_year = ("." not in raw and after != "%"
                       and before not in CURRENCY
                       and value.is_integer() and 1900 <= value < 2100)
            if is_year:
                continue
            found.append((_signed(value, work, m.start(), end), line_no, raw))
    return found


def source_values(text):
    """The whole values (rounded) the source carries."""
    return {round(value, 6) for value, _line, _raw in iter_numbers(text)}


def allowed_values(items):
    """The 'allowed' list (dates, counts) as whole values."""
    out = set()
    for item in items or []:
        try:
            out.add(round(float(str(item).replace(",", "")), 6))
        except ValueError:
            continue
    return out


def run_gate(checks, piece, source, run_cmd):
    """Run all checks. Returns (ok, errors). run_cmd(cmd, input, timeout) -> (code, out, err)."""
    errors = []
    piece_lower = piece.lower()

    for text in checks.get("required", []) or []:
        if str(text).lower() not in piece_lower:
            errors.append("missing required text: %r" % text)

    for text in checks.get("forbidden", []) or []:
        if str(text).lower() in piece_lower:
            errors.append("forbidden text present: %r" % text)

    length = checks.get("length") or {}
    if "min" in length and len(piece) < length["min"]:
        errors.append("too short: %d chars (min %d)" % (len(piece), length["min"]))
    if "max" in length and len(piece) > length["max"]:
        errors.append("too long: %d chars (max %d)" % (len(piece), length["max"]))

    numbers = checks.get("numbers") or {}
    allowed = allowed_values(numbers.get("allowed"))
    if numbers.get("only_from_source"):
        ok_values = source_values(source) | allowed
        for value, line_no, raw in iter_numbers(piece):
            if round(value, 6) not in ok_values:
                errors.append("line %d: number %s is not in the source"
                              % (line_no, raw))
    if numbers.get("from_source"):
        wanted = source_values(source)
        piece_vals = {round(v, 6) for v, _ln, _raw in iter_numbers(piece)}
        missing = [v for v in wanted if v not in piece_vals]
        min_count = numbers.get("min_count")
        if min_count is None:
            for v in missing:
                errors.append("number from source missing in piece: %s" % fmt_number(v))
        elif len(wanted) - len(missing) < min_count:
            errors.append("only %d of the source numbers appear (need %d)"
                          % (len(wanted) - len(missing), min_count))

    custom = checks.get("custom")
    if custom and custom.get("command"):
        timeout = custom.get("timeout", 30)
        code, out, err = run_cmd(custom["command"], piece, timeout)
        if code != 0:
            detail = (err or out or "").strip()
            errors.append("custom check failed (exit %d): %s" % (code, detail[:500]))

    return (not errors), errors
