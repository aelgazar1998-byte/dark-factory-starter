#!/usr/bin/env python3
"""dark-factory-starter tools / bill_report.py - where does your AI token bill actually go?

Read-only scanner for your own Claude Code session logs. For the last N days
it sums, per model: calls, input tokens, cache writes, cache reads, output
tokens - then prices them at the public list prices in prices.json. The
report also splits the bill by token kind (cache reads, cache writes,
output, input: USD and share), for all models together and for the most
expensive one ("Largest line: ...").

Privacy: the scanner never reads, keeps, or prints message text. It parses
each log line's JSON metadata, keeps only token-count fields, and discards
everything else - message ids are never printed, and your home directory
is shortened to ~/ in every path the report shows. Nothing leaves your
machine (no network calls at all).

Usage:
  python3 bill_report.py                      # last 30 days, default logs
  python3 bill_report.py --days 7
  python3 bill_report.py --path DIR           # scan a different logs folder
  python3 bill_report.py --days 30 --csv out  # also write a per-model CSV
  python3 bill_report.py --sample             # run on the bundled example

If no logs are found it says so and runs on the bundled sample_usage.csv,
so the command always shows something useful.

Exit codes: 0 ok, 2 bad input (missing prices file, bad --days).
Python 3 standard library only. Works on macOS, Windows and Linux.
"""
import argparse
import calendar
import csv
import glob
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
USAGE_FIELDS = ("input", "cw5", "cw1", "cr", "out")


def load_prices(path):
    """Load prices.json. Returns the parsed dict; raises on bad shape."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    models = data.get("models")
    if not isinstance(models, dict) or not models:
        raise ValueError("prices.json has no 'models' table")
    for key, row in models.items():
        if not (isinstance(row, list) and len(row) == 5):
            raise ValueError("prices.json: %s must be a list of 5 numbers" % key)
    return data


def match_price(model, prices):
    """Longest key of `prices` that prefixes (or appears in) the model name."""
    name = model.lower()
    best = None
    for key in prices:
        if name.startswith(key) or key in name:
            if best is None or len(key) > len(best):
                best = key
    return best


def cost_of(rec, price5):
    """List-price cost of one usage record. price5 = in, cw5, cw1, cr, out."""
    return (rec["input"] * price5[0] + rec["cw5"] * price5[1]
            + rec["cw1"] * price5[2] + rec["cr"] * price5[3]
            + rec["out"] * price5[4]) / 1e6


def cost_nocache_of(rec, price_in, price_out):
    """Same tokens with no prompt caching (everything priced as fresh input)."""
    all_in = rec["input"] + rec["cw5"] + rec["cw1"] + rec["cr"]
    return (all_in * price_in + rec["out"] * price_out) / 1e6


def extract_usage(entry):
    """Keep only the token-count fields of one assistant log line, or None.

    Message text (if present in the JSON) is parsed and dropped here;
    it is never copied into the returned record.
    """
    msg = entry.get("message") or {}
    usage = msg.get("usage")
    model = msg.get("model")
    if not usage or not model or model.startswith("<"):
        return None
    mid = msg.get("id") or entry.get("requestId") or entry.get("uuid")
    if not mid:
        mid = "%s|%s" % (entry.get("timestamp", ""), model)
    cc = usage.get("cache_creation") or {}
    cw5 = cc.get("ephemeral_5m_input_tokens")
    cw1 = cc.get("ephemeral_1h_input_tokens")
    total_cw = usage.get("cache_creation_input_tokens") or 0
    if cw5 is None and cw1 is None:
        cw5, cw1 = total_cw, 0
    rec = {
        "id": mid, "model": model,
        "input": usage.get("input_tokens") or 0,
        "cw5": cw5 or 0, "cw1": cw1 or 0,
        "cr": usage.get("cache_read_input_tokens") or 0,
        "out": usage.get("output_tokens") or 0,
    }
    rec["tokens"] = sum(rec[k] for k in USAGE_FIELDS)
    return rec


def parse_ts(ts):
    """ISO timestamp (UTC) -> epoch seconds, or None."""
    try:
        return calendar.timegm(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        return None


def scan_logs(root, days):
    """Scan root/**/*.jsonl. Returns (messages dict, files_scanned).

    Deduplicates by message id, keeping the max per field (a message can be
    streamed in several log lines).
    """
    cut = time.time() - days * 86400
    root = os.path.expanduser(root)
    messages = {}
    files = 0
    if not os.path.isdir(root):
        return messages, files
    pattern = os.path.join(root, "**", "*.jsonl")
    for path in sorted(glob.glob(pattern, recursive=True)):
        try:
            if os.path.getmtime(path) < cut:
                continue
        except OSError:
            continue
        files += 1
        with open(path, encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if '"usage"' not in line or '"assistant"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if entry.get("type") != "assistant":
                    continue
                rec = extract_usage(entry)
                if rec is None:
                    continue
                ts = parse_ts(entry.get("timestamp", ""))
                if ts is not None and ts < cut:
                    continue
                prev = messages.get(rec["id"])
                if prev is None:
                    messages[rec["id"]] = rec
                else:
                    for k in USAGE_FIELDS:
                        prev[k] = max(prev[k], rec[k])
    return messages, files


def build_rows(messages, prices):
    """Aggregate deduped messages into one row per model, priced."""
    agg = {}
    for rec in messages.values():
        row = agg.setdefault(rec["model"], {
            "model": rec["model"], "calls": 0,
            "input": 0, "cw5": 0, "cw1": 0, "cr": 0, "out": 0})
        row["calls"] += 1
        for k in USAGE_FIELDS:
            row[k] += rec[k]
    rows = []
    for row in agg.values():
        key = match_price(row["model"], prices["models"])
        row["price_key"] = key
        if key:
            p = prices["models"][key]
            row["cost"] = cost_of(row, p)
            row["cost_nocache"] = cost_nocache_of(row, p[0], p[4])
        else:
            row["cost"] = None
            row["cost_nocache"] = None
        rows.append(row)
    rows.sort(key=lambda r: -(r["cost"] if r["cost"] is not None else -1.0))
    return rows


def rows_from_csv(path, prices):
    """Load usage counts from a CSV (the sample, or a past --csv export).

    Accepted headers: model, calls, input, cache_writes_5m, cache_writes_1h,
    cache_reads, output. A merged 'cache_writes' column is also accepted
    (treated as 5-minute writes). Costs are recomputed from prices.json.
    """
    rows = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not row.get("model"):
                continue
            def num(col, default=0):
                try:
                    return int(float((row.get(col) or "").strip() or default))
                except ValueError:
                    return default
            if "cache_writes_5m" in row or "cache_writes_1h" in row:
                cw5 = num("cache_writes_5m")
                cw1 = num("cache_writes_1h")
            else:
                cw5, cw1 = num("cache_writes"), 0
            rec = {"model": row["model"].strip(), "calls": num("calls", 1),
                   "input": num("input"), "cw5": cw5, "cw1": cw1,
                   "cr": num("cache_reads"), "out": num("output")}
            rec["price_key"] = match_price(rec["model"], prices["models"])
            if rec["price_key"]:
                p = prices["models"][rec["price_key"]]
                rec["cost"] = cost_of(rec, p)
                rec["cost_nocache"] = cost_nocache_of(rec, p[0], p[4])
            else:
                rec["cost"] = None
                rec["cost_nocache"] = None
            rows.append(rec)
    rows.sort(key=lambda r: -(r["cost"] if r["cost"] is not None else -1.0))
    return rows


def ratios(row):
    """(hit_rate, reuse_ratio, output_share) for one row; None where undefined."""
    denom = row["cr"] + row["cw5"] + row["cw1"] + row["input"]
    hit = (row["cr"] / denom) if denom else None
    reuse = (row["cr"] / (row["cw5"] + row["cw1"])) if (row["cw5"] + row["cw1"]) else None
    return hit, reuse


def kind_costs(rec, price5):
    """The bill split by token kind, USD list price. price5 = in, cw5, cw1, cr, out.
    Order: cache reads, cache writes, output, input. Sums to cost_of(rec)."""
    return {
        "cache reads": rec["cr"] * price5[3] / 1e6,
        "cache writes": (rec["cw5"] * price5[1] + rec["cw1"] * price5[2]) / 1e6,
        "output": rec["out"] * price5[4] / 1e6,
        "input": rec["input"] * price5[0] / 1e6,
    }


def fmt_kinds(kc, total):
    """"cache reads $2.17 (30%), ..." - each kind as USD and share of total."""
    return ", ".join("%s $%s (%s)" % (name, "{:,.2f}".format(value),
                                      fmt_pct(value / total) if total else "-")
                     for name, value in kc.items())


def _rec_tokens(rec):
    return rec.get("tokens") or sum(rec[k] for k in USAGE_FIELDS)


def fmt_largest(rec, prices):
    """"Largest line: ..." for the most expensive model line - no message ids."""
    key = match_price(rec["model"], prices["models"])
    tokens = fmt_int(_rec_tokens(rec))
    if not key:
        return "Largest line: %s - %s tokens, list-price n/a (add it to prices.json)." % (
            rec["model"], tokens)
    kc = kind_costs(rec, prices["models"][key])
    cost = sum(kc.values())
    top = max(kc, key=kc.get)
    return ("Bill by kind, most expensive model (%s, $%s): %s.\n"
            "Largest line: %s, %s of the %s bill." % (
                rec["model"], "{:,.2f}".format(cost), fmt_kinds(kc, cost),
                top, fmt_pct(kc[top] / cost) if cost else "-", rec["model"]))


def shorten_path(path):
    """Anything under the home folder becomes ~/... : the full home path
    is never printed."""
    if not path:
        return path
    home = os.path.expanduser("~")
    if path == home:
        return "~/"
    if path.startswith(home + os.sep):
        return "~" + path[len(home):]
    return path


def fmt_int(v):
    return "{:,}".format(int(v))


def fmt_cost(v):
    return "n/a" if v is None else "{:,.2f}".format(v)


def fmt_pct(v):
    return "-" if v is None else "{:.1f}%".format(v * 100)


def write_csv(rows, path):
    cols = ["model", "price_key", "calls", "input", "cache_writes_5m",
            "cache_writes_1h", "cache_reads", "output", "cost_usd",
            "cost_nocache_usd"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(cols)
        for r in rows:
            writer.writerow([r["model"], r["price_key"] or "unpriced", r["calls"],
                             r["input"], r["cw5"], r["cw1"], r["cr"], r["out"],
                             "" if r["cost"] is None else "%.6f" % r["cost"],
                             "" if r["cost_nocache"] is None else "%.6f" % r["cost_nocache"]])


def fmt_report(meta, rows, largest, prices, prices_date):
    out = []
    out.append("Days: %d | source: %s | log files: %s | assistant calls: %s"
               % (meta["days"], meta["source"], meta["files"], meta["unique"]))
    out.append("Prices: prices.json dated %s - update it before quoting any number." % prices_date)
    out.append("")
    header = ("%-22s %7s %11s %11s %12s %10s %10s %7s %7s %8s %6s" %
              ("model", "calls", "input", "cache_wr", "cache_rd", "output",
               "cost USD", "share", "hit", "reuse", "out%"))
    out.append(header)
    out.append("-" * len(header))
    total_cost = sum(r["cost"] for r in rows if r["cost"] is not None)
    total_out = sum(r["out"] for r in rows)
    for r in rows:
        cw = r["cw5"] + r["cw1"]
        hit, reuse = ratios(r)
        out.append("%-22s %7s %11s %11s %12s %10s %10s %7s %7s %8s %6s" % (
            r["model"][:22], fmt_int(r["calls"]), fmt_int(r["input"]),
            fmt_int(cw), fmt_int(r["cr"]), fmt_int(r["out"]),
            fmt_cost(r["cost"]),
            fmt_pct(r["cost"] / total_cost) if (r["cost"] is not None and total_cost) else "-",
            fmt_pct(hit),
            ("-" if reuse is None else "%.1fx" % reuse),
            fmt_pct(r["out"] / total_out) if total_out else "-"))
    cw_t = sum(r["cw5"] + r["cw1"] for r in rows)
    cr_t = sum(r["cr"] for r in rows)
    in_t = sum(r["input"] for r in rows)
    calls_t = sum(r["calls"] for r in rows)
    nocache_t = sum(r["cost_nocache"] for r in rows if r["cost_nocache"] is not None)
    hit_t = cr_t / (cr_t + cw_t + in_t) if (cr_t + cw_t + in_t) else None
    out.append("-" * len(header))
    out.append("%-22s %7s %11s %11s %12s %10s %10s %7s %7s %8s %6s" % (
        "TOTAL", fmt_int(calls_t), fmt_int(in_t), fmt_int(cw_t), fmt_int(cr_t),
        fmt_int(total_out), fmt_cost(total_cost), "100%",
        fmt_pct(hit_t),
        ("-" if not cw_t else "%.1fx" % (cr_t / cw_t)),
        "100%"))
    if nocache_t:
        out.append("Same tokens with no prompt caching: $%s (vs $%s with caching)."
                   % ("{:,.2f}".format(nocache_t), "{:,.2f}".format(total_cost)))
    kind_totals = {k: 0.0 for k in ("cache reads", "cache writes", "output", "input")}
    for r in rows:
        key = r.get("price_key")
        if key:
            for k, v in kind_costs(r, prices["models"][key]).items():
                kind_totals[k] += v
    if total_cost:
        out.append("Bill by kind, all models: %s." % fmt_kinds(kind_totals, total_cost))
    if any(r["cost"] is None for r in rows):
        out.append("n/a = model not in prices.json; add it there to price it.")
    if largest is not None:
        out.append(fmt_largest(largest, prices))
    out.append("Message text is never read, kept, or printed - only token counts.")
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Summarise where your Claude Code token bill goes (read-only).")
    parser.add_argument("--days", type=int, default=30,
                        help="how many days back to scan (default 30)")
    parser.add_argument("--path", default=None,
                        help="logs folder (default: ~/.claude/projects)")
    parser.add_argument("--prices", default=os.path.join(HERE, "prices.json"),
                        help="prices file (default: prices.json next to this script)")
    parser.add_argument("--csv", nargs="?", const="usage_by_model.csv", default=None,
                        metavar="FILE", help="also write per-model CSV (default: usage_by_model.csv)")
    parser.add_argument("--sample", action="store_true",
                        help="run on the bundled sample_usage.csv instead of your logs")
    args = parser.parse_args(argv)
    if args.days < 1:
        parser.error("--days must be 1 or more")
    try:
        prices = load_prices(args.prices)
    except (OSError, ValueError) as exc:
        print("Cannot load prices file: %s" % exc, file=sys.stderr)
        return 2

    largest = None
    if args.sample:
        messages, files = {}, 0
        root = None
    else:
        root = args.path or os.path.expanduser("~/.claude/projects")
        messages, files = scan_logs(root, args.days)
    if messages:
        rows = build_rows(messages, prices)
        largest = rows[0]  # the most expensive model, not the biggest single call
        meta = {"days": args.days, "source": "your logs (%s)" % shorten_path(root),
                "files": files, "unique": len(messages)}
    else:
        if not args.sample:
            print("No Claude Code logs found in %s - running the bundled "
                  "sample_usage.csv instead." % (shorten_path(root) or "(--sample)"))
        sample = os.path.join(HERE, "sample_usage.csv")
        rows = rows_from_csv(sample, prices)
        meta = {"days": args.days, "source": "bundled sample_usage.csv",
                "files": files, "unique": sum(r["calls"] for r in rows)}
        if rows:
            largest = rows[0]  # most expensive model line becomes the largest line
    if not rows:
        print("No usage data found (empty logs and empty sample).")
        return 0
    print(fmt_report(meta, rows, largest, prices, prices.get("fetched", "?")))
    if args.csv:
        write_csv(rows, args.csv)
        print("CSV written: %s" % args.csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
