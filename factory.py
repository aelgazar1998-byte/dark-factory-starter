#!/usr/bin/env python3
"""dark-factory-starter - interview, production line, gate, judge, earned autonomy.

Python 3 standard library only. Commands run without shell=True, with a timeout.
"""
import argparse
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
# Keep the repo free of __pycache__: .pyc files embed absolute source paths,
# which leaks the machine layout when the folder is shared.
sys.dont_write_bytecode = True


def clean_bytecode(root=ROOT):
    """Remove any __pycache__ left under the starter repo (e.g. by an earlier import)."""
    for dirpath, dirnames, _files in os.walk(root):
        if "__pycache__" in dirnames:
            shutil.rmtree(os.path.join(dirpath, "__pycache__"), ignore_errors=True)
            dirnames.remove("__pycache__")

from factorylib import autonomy                   # noqa: E402
from factorylib import demo as demo_mod          # noqa: E402
from factorylib import interview as interview_mod  # noqa: E402
from factorylib import project, runner            # noqa: E402
from factorylib.interview import Interview        # noqa: E402
from factorylib.runner import RedLineError        # noqa: E402
from factorylib.status import render_status       # noqa: E402
from factorylib.store import Store, now_iso       # noqa: E402

INTERVIEW_JSON = os.path.join(ROOT, "interview.json")


def _report_red_lines(config):
    """init tells the user when answers added a red-line category."""
    for line_name, line in config.get("lines", {}).items():
        cats = line.get("categories") or []
        if cats:
            print("")
            print("RED LINE CATEGORY ADDED: your answers mention %s, so the "
                  "'%s' category is now on this line."
                  % (", ".join(cats), ", ".join(cats)))
            print("Every piece of line '%s' waits for your review - a judge "
                  "ACCEPT is never applied to red lines." % line_name)


def finish_init(directory, answers):
    """Shared tail of init: build, write, red-line notice, warning, message."""
    config = project.build_config(answers)
    project.write_outputs(directory, config)
    _report_red_lines(config)
    _warn_time_fit(answers)
    print("")
    print("Factory written to %s" % os.path.abspath(directory))
    print("Files: factory.json, FACTORY.md, PLAN.md, lines/%s/{brief.md, acceptance.md, checks.json}"
          % config["name"])
    print("Next: read lines/%s/brief.md, tighten checks.json, then: python3 factory.py run %s <input-file>"
          % (config["name"], config["name"]))
    return 0


def _warn_time_fit(answers):
    """Same time-fit warning as the interview, but never changes numbers."""
    mpd = answers.get("minutes_per_day")
    mpr = answers.get("minutes_per_review")
    ppw = answers.get("pieces_per_week")
    if not (mpd and mpr and ppw):
        return
    available, needed_start = interview_mod.time_fit(mpd, mpr, ppw, 100)
    target_pct = answers.get("review_target_pct", 100)
    _, needed_target = interview_mod.time_fit(mpd, mpr, ppw, target_pct)
    if needed_start > available:
        print("TIME WARNING: at 100%% review your weeks need %.0f minutes "
              "but you have %.0f (pieces x review%% x minutes)." % (needed_start, available))
    proposal = interview_mod.fit_proposal(mpd, mpr, ppw, target_pct)
    if proposal:
        print("TIME WARNING: even at your %d%% target this needs %.0f min/week "
              "but you have %.0f." % (target_pct, needed_target, available))
        print("Numbers that fit: %d pieces/week at %d%% review, %d min per review."
              % (proposal["pieces_per_week"], proposal["review_pct"],
                 proposal["minutes_per_review"]))
        print("Adjust answers.json (or the interview) if this does not fit.")


def cmd_init(args):
    directory = args.dir or os.getcwd()
    if args.answers:
        return cmd_init_answers(directory, args.answers)
    interview = Interview(INTERVIEW_JSON)
    answers = interview.run(directory, fresh=args.fresh)
    if answers is None:
        return 1
    return finish_init(directory, answers)


def cmd_init_answers(directory, answers_path):
    """init --answers FILE: same validation as the interview, all errors listed."""
    try:
        with open(answers_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except OSError as exc:
        print("Could not read answers file: %s" % exc)
        return 2
    except ValueError as exc:
        print("%s is not valid JSON: %s" % (answers_path, exc))
        return 2
    if not isinstance(raw, dict):
        print("%s must hold a JSON object mapping question ids to answers." % answers_path)
        return 2
    questions = interview_mod.load_questions(INTERVIEW_JSON)
    answers, errors = interview_mod.validate_answer_map(raw, questions)
    if errors:
        print("The interview refused %d answer(s) - fix %s and run again:"
              % (len(errors), answers_path))
        for err in errors:
            print("  - %s" % err)
        return 2
    print("All %d answers valid (%s)." % (len(questions), answers_path))
    return finish_init(directory, answers)


def cmd_run(args):
    store = Store(args.dir or os.getcwd())
    if args.input == "-":
        source = sys.stdin.read()
    else:
        with open(args.input, "r", encoding="utf-8") as f:
            source = f.read()
    try:
        runner.run_line(store, args.line, source)
    except RedLineError as exc:
        print("REFUSED: %s" % exc)
        return 2
    return 0


def cmd_queue(args):
    store = Store(args.dir or os.getcwd())
    items = store.queue_list()
    if not items:
        print("Queue is empty. Nothing waits for you.")
        return 0
    for item in items:
        print("%s  [%s]  line=%s" % (item["id"], item["type"], item.get("line", "")))
        print("   %s" % item.get("note", "")[:160])
        if item.get("gate_errors"):
            for err in item["gate_errors"][:3]:
                print("   - %s" % err[:160])
    return 0


def cmd_approve(args):
    store = Store(args.dir or os.getcwd())
    item = store.queue_get(args.id)
    if not item:
        print("No pending item %s" % args.id)
        return 1
    store.queue_resolve(args.id, "approve")
    print("Approved %s. It counts as an accepted piece." % args.id)
    return 0


def cmd_reject(args):
    reason = (args.reason or "").strip()
    if not reason:
        print("reject needs a reason: reject <id> --reason \"...\"")
        print("The reason is saved as a rule proposal, so the line gets better.")
        return 2
    store = Store(args.dir or os.getcwd())
    item = store.queue_get(args.id)
    if not item:
        print("No pending item %s" % args.id)
        return 1
    resolution = "overturn" if item.get("type") == "review" else "reject"
    store.queue_resolve(args.id, resolution, reason)
    if resolution == "overturn":
        print("Overturned %s. Review moves back a level and the reason is saved as a rule proposal."
              % args.id)
    else:
        print("Rejected %s. Reason saved as a rule proposal." % args.id)
    return 0


def cmd_overturn(args):
    """An auto-accepted piece turned out wrong: review back a level, the
    reason becomes a rule proposal, the file leaves out/."""
    reason = (args.reason or "").strip()
    if not reason:
        print("overturn needs a reason: overturn <file> --reason \"...\"")
        print("The reason is saved as a rule proposal, so the line gets better.")
        return 2
    store = Store(args.dir or os.getcwd())
    path = os.path.abspath(args.file)
    out_prefix = os.path.join(store.dir, "lines")
    if not os.path.isfile(path) or not path.startswith(out_prefix + os.sep):
        print("Not a piece of this factory: %s" % args.file)
        print("Overturn works on accepted pieces in lines/<line>/out/.")
        return 2
    parts = os.path.relpath(path, out_prefix).split(os.sep)
    if len(parts) != 3 or parts[1] != "out":
        print("Not an accepted piece (expected lines/<line>/out/<file>): %s" % args.file)
        return 2
    line_name, fname = parts[0], parts[2]
    state = store.load_state()
    state["overturned"] = state.get("overturned", 0) + 1
    state = autonomy.on_overturned(state)
    state.setdefault("proposals", []).append({
        "ts": now_iso(), "line": line_name, "item": fname, "reason": reason,
    })
    os.remove(path)
    store.save_state(state)
    store.log("overturn", line=line_name, note="%s: %s" % (fname, reason))
    print("Overturned %s (line %s). Review moves back a level to %d%% - the "
          "streak starts over." % (fname, line_name, state["review_pct"]))
    print("The reason is saved as a rule proposal; the piece left out/.")
    return 0


def cmd_status(args):
    store = Store(args.dir or os.getcwd())
    print(render_status(store))
    return 0


def cmd_kpi(args):
    """Record one real KPI measurement; status shows it as 'measured'."""
    store = Store(args.dir or os.getcwd())
    factory = store.load_factory()
    names = [k["name"] for k in factory["target"]["kpis"]]
    if args.name not in names:
        print("Unknown KPI: %s" % args.name)
        print("This factory tracks: %s" % (", ".join(names) or "none"))
        return 2
    try:
        value = float(args.value)
    except ValueError:
        print("value must be a number: %s" % args.value)
        return 2
    state = store.load_state()
    state.setdefault("kpi_current", {})[args.name] = value
    store.save_state(state)
    store.log("kpi", note="%s=%g" % (args.name, value))
    print("Recorded %s = %g. Status now shows it as measured." % (args.name, value))
    return 0


def _read_at(store_dir, path):
    """Read a file relative to the factory directory ('-' is not needed here)."""
    full = path if os.path.isabs(path) else os.path.join(store_dir, path)
    with open(full, "r", encoding="utf-8") as f:
        return f.read()


def cmd_gate(args):
    """Run the gate on a piece file, without a worker (checks + piece + source)."""
    from factorylib.gate import run_gate
    from factorylib.runner import load_checks, run_command
    store = Store(args.dir or os.getcwd())
    checks_path = args.checks if os.path.isabs(args.checks) \
        else os.path.join(store.dir, args.checks)
    if not os.path.exists(checks_path):
        print("Could not read checks: no such file: %s" % args.checks)
        return 2
    try:
        checks = load_checks(checks_path)
        piece = _read_at(store.dir, args.piece)
        source = _read_at(store.dir, args.source)
    except OSError as exc:
        print("Could not read file: %s" % exc)
        return 2
    ok, errors = run_gate(checks, piece, source, run_command)
    if ok:
        print("GATE PASS - all checks ok.")
        return 0
    print("GATE FAIL - %d error(s):" % len(errors))
    for err in errors:
        print("  - %s" % err)
    return 1


def cmd_demo(args):
    return demo_mod.run()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("init", help="run the interview and write the factory")
    p.add_argument("dir", nargs="?", help="target directory (default: current)")
    p.add_argument("--fresh", action="store_true", help="ignore any saved interview state")
    p.add_argument("--answers", metavar="FILE",
                   help="skip the interview: read a JSON file of id -> answer, "
                        "validated like the interview")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("run", help="run a line on an input file ('-' for stdin)")
    p.add_argument("line")
    p.add_argument("input")
    p.add_argument("--dir", help="factory directory (default: current)")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("queue", help="pieces waiting for you")
    p.add_argument("--dir")
    p.set_defaults(func=cmd_queue)

    p = sub.add_parser("approve", help="approve a queued piece")
    p.add_argument("id")
    p.add_argument("--dir")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("reject", help="reject a queued piece; reason is required")
    p.add_argument("id")
    p.add_argument("--reason", required=True)
    p.add_argument("--dir")
    p.set_defaults(func=cmd_reject)

    p = sub.add_parser("overturn",
                       help="an accepted piece was wrong: review back a level, "
                            "reason becomes a rule proposal, file leaves out/")
    p.add_argument("file", help="path to the piece, e.g. lines/<line>/out/<file>.md")
    p.add_argument("--reason", required=True)
    p.add_argument("--dir")
    p.set_defaults(func=cmd_overturn)

    p = sub.add_parser("status", help="KPIs, pass rate, autonomy, human minutes")
    p.add_argument("--dir")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("kpi", help='record a KPI measurement: kpi "<name>" <value>')
    p.add_argument("name")
    p.add_argument("value")
    p.add_argument("--dir")
    p.set_defaults(func=cmd_kpi)

    p = sub.add_parser("gate",
                       help="run the gate on a piece file without a worker: "
                            "gate <checks.json> <piece-file> <source-file>")
    p.add_argument("checks")
    p.add_argument("piece")
    p.add_argument("source")
    p.add_argument("--dir")
    p.set_defaults(func=cmd_gate)

    sub.add_parser("demo", help="full flow with a fake worker and judge (no AI)").set_defaults(func=cmd_demo)

    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        clean_bytecode()
        return 1
    try:
        return args.func(args)
    finally:
        clean_bytecode()


if __name__ == "__main__":
    sys.exit(main())
