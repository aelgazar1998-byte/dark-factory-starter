"""Demo: the full flow with fake worker and judge - no AI, no network.

fail -> retry -> pass -> judge -> queue -> approve. Everything runs in a
temporary folder (tempfile.mkdtemp) that is deleted when the demo ends -
the demo never writes into the folder it is started from.
"""
import json
import os
import shutil
import tempfile

from .project import build_state
from .runner import run_line
from .store import Store

WORKER_SRC = '''import sys
text = sys.stdin.read()
if "FEEDBACK" in text:
    print("MONTHLY DIGEST - June report: 250 units sold, revenue 1250.")
    print("All numbers come straight from the source.")
else:
    print("Working on it.")
'''

JUDGE_SRC = '''import json, sys
data = json.load(sys.stdin)
print("ACCEPT - the piece contains the required header and the source numbers.")
'''


def make_config():
    return {
        "name": "digest",
        "created": "demo",
        "work": {"weekly_manual": ["write the monthly digest"], "first_task": "write the monthly digest",
                 "frequency": "monthly", "facts_source": "the June report"},
        "target": {"result_7d": "first digest produced", "result_30d": "review at 50%",
                   "result_90d": "review at 5%", "kpis":
                   [{"name": "digests per month", "today": 1, "target": 1}]},
        "models": {"ai_tool": "demo (no AI)", "worker_model": "fake worker",
                   "judge_model": "fake judge", "worker_command": ["PYTHON", "demo_worker.py"],
                   "judge_command": ["PYTHON", "demo_judge.py"], "monthly_budget": 0},
        "access": {"may_read": ["the demo folder"], "may_write": ["the demo folder"]},
        "review": {"run_without_you": ["draft the digest"], "needs_you": ["anything a client sees"],
                   "minutes_per_day": 30, "minutes_per_review": 5,
                   "pieces_per_week": 1, "review_target_pct": 5},
        "quality": {"accepted": ["Contains the exact phrase 'MONTHLY DIGEST' at the start",
                                 "Every number from the source appears in the text"],
                    "rejected": ["Contains the phrase 'Working on it'",
                                 "Mentions a number that is not in the source"],
                    "excellent": ["The first sentence states the main fact"]},
        "stop_rule": {"max_tries": 3},
        "lines": {"digest": {"task": "write the monthly digest",
                             "worker_command": ["PYTHON", "demo_worker.py"],
                             "judge_command": ["PYTHON", "demo_judge.py"],
                             "max_tries": 3, "categories": [],
                             "checks": "checks.json"}},
        "red_lines_locked": True,
    }


def run(out=None):
    out = out or (lambda s: print(s))
    target = tempfile.mkdtemp(prefix="dark-factory-demo-")
    try:
        return _run_in(target, out)
    finally:
        shutil.rmtree(target, ignore_errors=True)


def _run_in(target, out):
    config = make_config()
    with open(os.path.join(target, "demo_worker.py"), "w") as f:
        f.write(WORKER_SRC)
    with open(os.path.join(target, "demo_judge.py"), "w") as f:
        f.write(JUDGE_SRC)
    with open(os.path.join(target, "checks.json"), "w") as f:
        json.dump({"required": ["MONTHLY DIGEST"], "forbidden": ["working on it"],
                   "length": {"min": 10, "max": 5000},
                   "numbers": {"from_source": True, "only_from_source": True,
                               "min_count": None, "allowed": []},
                   "custom": None}, f, indent=2)
        f.write("\n")

    store = Store(target)
    store.save_factory(config)
    state = build_state(config)
    state["levels"] = [100, 50, 20, 5]
    store.save_state(state)

    source = "June report: 250 units sold, revenue 1250."
    out("DEMO 1/5 run: worker fails the gate on try 1, sees the errors, passes on try 2")
    result = run_line(store, "digest", source, out=out)
    if result.get("status") != "queued" or "queue_id" not in result:
        out("DEMO FAILED: expected a queued review item")
        return 1

    item = store.queue_get(result["queue_id"])
    if not item or item["type"] != "review":
        out("DEMO FAILED: expected a review item, got %s" % (item or {}).get("type"))
        return 1

    out("")
    out("DEMO 2/5 queue:")
    for it in store.queue_list():
        out("  %s  %s  %s" % (it["id"], it["type"], it["note"][:70]))

    out("")
    out("DEMO 3/5 approve %s (human review, 100%% level)" % item["id"])
    store.queue_resolve(item["id"], "approve")

    out("")
    out("DEMO 4/5 red line: the judge would accept, but publish always needs a human")
    result2 = run_line(store, "digest", "June report: 250 units sold, revenue 1250.",
                       out=out, categories=["publish"])
    if result2.get("status") != "queued":
        out("DEMO FAILED: expected red-line queue")
        return 1
    red_item = store.queue_get(result2["queue_id"])
    if red_item["type"] != "redline":
        out("DEMO FAILED: expected redline type")
        return 1
    store.queue_resolve(red_item["id"], "reject", reason="publish needs me every time")

    out("")
    out("DEMO 5/5 status:")
    from .status import render_status
    out(render_status(store))
    out("")
    out("DEMO OK - fail, retry, pass, judge, queue, approve, red line, reject.")
    out("The demo ran in a temporary folder and it is deleted now - "
        "nothing was written next to this repo.")
    return 0
