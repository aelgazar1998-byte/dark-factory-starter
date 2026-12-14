"""Build the factory from interview answers: factory.json, FACTORY.md, PLAN.md, lines/."""
import json
import os
import re

from . import autonomy
from .store import Store, now_iso, slugify

RED_LINE_TEXT = ("money, publishing, sending, deleting, contracts "
                 "(always human; no setting can turn this off)")

# Answers that mention a red-line topic add that category automatically
# (init prints a notice). The list is deliberately about topics, not one
# magic word: payment, publishing, sending, deleting and contracts.
RED_LINE_KEYWORDS = (
    ("money", ("pay", "pays", "paying", "paid", "payment", "payments", "money",
               "budget", "budgets", "invoice", "invoices", "charge", "charges",
               "refund", "refunds", "purchase", "purchases", "spend", "spends",
               "spending")),
    ("publish", ("publish", "publishes", "publishing", "published", "post",
                 "posts", "posted", "posting", "upload", "uploads", "uploading",
                 "go live")),
    ("send", ("send", "sends", "sending", "sent", "email", "emails", "mail",
              "mails", "mailed", "newsletter", "newsletters", "sms")),
    ("delete", ("delete", "deletes", "deleting", "deleted", "deletion",
                "remove", "removes", "removing", "removed", "erase", "wipe",
                "purge")),
    ("contract", ("contract", "contracts", "contractual", "agreement",
                  "agreements", "nda", "nda's")),
)


def _answer_texts(value):
    """Every string an answer carries (scans values, never question ids)."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            for text in _answer_texts(item):
                yield text
    elif isinstance(value, (list, tuple)):
        for item in value:
            for text in _answer_texts(item):
                yield text


def detect_red_categories(answers):
    """Red-line categories the answers mention, in the fixed order.

    A piece about invoices or payments is money; about posts or uploads is
    publishing; about emails or newsletters is sending; about deletions is
    delete; about contracts is contract. False positives cost a little
    review time; false negatives hand an irreversible action to a machine -
    so the net is wide on purpose.
    """
    text = " \n".join(t.lower() for t in _answer_texts(answers))
    found = []
    for cat, words in RED_LINE_KEYWORDS:
        pattern = r"\b(%s)\b" % "|".join(re.escape(w) for w in words)
        if re.search(pattern, text):
            found.append(cat)
    return found


def canonicalize(answers, interview_path=None):
    """Run string answers through their validation spec; keep structured ones.

    The interview returns validated values already; this lets a plain
    id -> string map (tests, scripts) build a factory the same way.
    """
    import os

    from .interview import load_questions, validate_answer

    if interview_path is None:
        interview_path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "interview.json")
    cleaned = {}
    for q in load_questions(interview_path):
        value = answers.get(q["id"])
        if isinstance(value, str):
            ok, value2, err = validate_answer(q["validation"], value)
            if not ok:
                raise ValueError("%s: %s" % (q["id"], err))
            value = value2
        cleaned[q["id"]] = value
    return cleaned


def build_config(answers):
    answers = canonicalize(answers)
    line_name = slugify(answers["first_task"])
    return {
        "name": line_name,
        "created": now_iso(),
        "work": {
            "weekly_manual": answers["weekly_manual"],
            "first_task": answers["first_task"],
            "frequency": answers["frequency"],
            "facts_source": answers["facts_source"],
        },
        "target": {
            "result_7d": answers["result_7d"],
            "result_30d": answers["result_30d"],
            "result_90d": answers["result_90d"],
            "kpis": answers["kpis"],
        },
        "models": {
            "ai_tool": answers["ai_tool"],
            "worker_model": answers["worker_model"],
            "judge_model": answers["judge_model"],
            "worker_command": answers["worker_command"],
            "judge_command": answers["judge_command"],
            "monthly_budget": answers["monthly_budget"],
        },
        "access": {
            "may_read": answers["may_read"],
            "may_write": answers["may_write"],
        },
        "review": {
            "run_without_you": answers["run_without_you"],
            "needs_you": answers["needs_you"],
            "fixed_steps": answers.get("fixed_steps") or [],
            "minutes_per_day": answers["minutes_per_day"],
            "minutes_per_review": answers["minutes_per_review"],
            "pieces_per_week": answers["pieces_per_week"],
            "review_target_pct": answers["review_target_pct"],
        },
        "quality": {
            "accepted": answers["accepted_rules"],
            "rejected": answers["rejected_rules"],
            "excellent": answers["excellent_rules"],
        },
        "stop_rule": {"max_tries": answers["max_tries"]},
        "lines": {
            line_name: {
                "task": answers["first_task"],
                "worker_command": answers["worker_command"],
                "judge_command": answers["judge_command"],
                "max_tries": answers["max_tries"],
                "categories": detect_red_categories(answers),
                "checks": os.path.join("lines", line_name, "checks.json"),
            }
        },
        "red_lines_locked": True,
    }


def build_state(config):
    state = Store(os.curdir).default_state()
    state["levels"] = autonomy.build_levels(config["review"]["review_target_pct"])
    state["review_pct"] = 100
    state["level_index"] = 0
    state["streak"] = 0
    return state


def write_outputs(directory, config):
    store = Store(directory)
    store.save_factory(config)
    store.save_state(build_state(config))
    line_name = config["name"]
    line_dir = os.path.join(directory, "lines", line_name)
    os.makedirs(line_dir, exist_ok=True)
    write_factories_md(directory, config)
    write_plan_md(directory, config)
    write_line_files(line_dir, config, line_name)
    return line_dir


def bullet_list(items):
    return "\n".join("- %s" % i for i in items)


def write_factories_md(directory, config):
    r = config["review"]
    levels = autonomy.build_levels(r["review_target_pct"])
    text = """# FACTORY.md

One production line: **{task}** ({freq}). Facts come from: {facts}.

## Who does what
- Worker: {wmodel} (`{wcmd}`)
- Judge: {jmodel} (`{jcmd}`)
- The judge sees the piece, the source it was made from, and the acceptance
  rules. It never sees the worker's earlier tries, the gate errors or the
  worker's notes. The gate runs first and is mechanical.

## Earned autonomy
Review starts at **100%**. After 20 accepted pieces in a row that you did not
overturn, review steps down: {levels}. One overturned piece moves it back a
level. It never goes below 5%.

## Red lines (always need a human)
{red}

## What the line may write
A line only writes to its own out/ folder: accepted pieces go to
lines/{name}/out/ - nowhere else, no matter what the worker prints. The
factory's own bookkeeping (queue/, state.json, log.jsonl) stays inside the
factory folder too. Anything your answers list under "may write" beyond
that is not touched by the starter.

## Access
- May read: {read}
- May write: {write}

## Commands
- `python3 factory.py init` - run the interview
- `python3 factory.py run <line> <input-file>` - produce one piece
- `python3 factory.py queue` - what waits for you
- `python3 factory.py approve <id>` / `reject <id> --reason "..."`
- `python3 factory.py status` - KPIs, pass rate, autonomy level
- `python3 factory.py kpi "<name>" <value>` - record a KPI measurement

## Stop rule
The worker gets **{tries}** tries. After that the piece comes to you.
""".format(
        task=config["work"]["first_task"], freq=config["work"]["frequency"],
        facts=config["work"]["facts_source"],
        wmodel=config["models"]["worker_model"],
        wcmd=" ".join(config["models"]["worker_command"]),
        jmodel=config["models"]["judge_model"],
        jcmd=" ".join(config["models"]["judge_command"]),
        levels=" -> ".join("%s%%" % lv for lv in levels),
        red=RED_LINE_TEXT,
        read=", ".join(config["access"]["may_read"]),
        write=", ".join(config["access"]["may_write"]),
        tries=config["stop_rule"]["max_tries"],
        name=config["name"],
    )
    with open(os.path.join(directory, "FACTORY.md"), "w", encoding="utf-8") as f:
        f.write(text)


def write_plan_md(directory, config):
    t = config["target"]
    r = config["review"]
    kpi_lines = "\n".join("- %s: today %s -> target %s"
                          % (k["name"], k["today"], k["target"]) for k in t["kpis"])
    script_lines = bullet_list(r.get("fixed_steps") or [])
    agent_lines = bullet_list(r["run_without_you"])
    human_lines = bullet_list(r["needs_you"])
    text = """# PLAN.md

## Day 1
- Read `lines/{name}/brief.md` and `lines/{name}/acceptance.md`.
- Tighten `lines/{name}/checks.json` (add required/forbidden text from your rules).
- Run the first piece: `python3 factory.py run {name} <input-file>`.
- Review it in the queue. You are at 100% review - that is the point.

## First week (7 days)
- Goal: {r7}
- Review every piece. Watch `status`: pass rate and retries.
- {ppw} pieces/week at {mpr} min per review = {week_load} min of your time.

## First month (30 days)
- Goal: {r30}
- 20 accepted pieces in a row without an overturn -> review drops to 50%.
- One overturn -> back to 100%. The ladder is honest both ways.

## Day 90
- Goal: {r90}
- Expected review level: {target}%. Red lines still need you every time.

## Step types

Every step of the task is one of three kinds (see docs/SCRIPT_OR_AGENT.md
for how to decide, and how a broken script comes back to the agent):

**SCRIPT** - fixed steps, same inputs, same steps, same result. Write it as a
script with a test; the agent repairs it when the world changes.

{script}

**AGENT** - judgment work that may run without you, inside the whitelist and
the access limits:

{agent}

**HUMAN** - always you, no matter what (the red lines: {red}):

{human}

## KPIs
{kpis}
""".format(
        name=config["name"], r7=t["result_7d"], r30=t["result_30d"], r90=t["result_90d"],
        ppw=r["pieces_per_week"], mpr=r["minutes_per_review"],
        week_load=int(r["pieces_per_week"] * r["minutes_per_review"]),
        target=r["review_target_pct"], kpis=kpi_lines,
        script=script_lines, agent=agent_lines, human=human_lines,
        red=RED_LINE_TEXT,
    )
    with open(os.path.join(directory, "PLAN.md"), "w", encoding="utf-8") as f:
        f.write(text)


def write_line_files(line_dir, config, line_name):
    q = config["quality"]
    brief = """# brief.md - {task}

Produce one piece for this task: **{task}** ({freq}).

## Facts
Use only facts from: {facts}.

## Worker
You receive brief.md, then acceptance.md, then the input on stdin - the
input is the last thing. The piece goes to stdout. If the gate rejects
your piece, your previous piece and the exact errors come back to you as
feedback. A line only writes to lines/{name}/out/ - never anywhere else.

## Stop rule
You get **{tries}** tries. After that the piece goes to a human.

## Must be true (accepted)
{accepted}

## Must never be true (rejected)
{rejected}

## Goals (excellent)
{excellent}

## Red lines
{red}
""".format(
        task=config["work"]["first_task"], freq=config["work"]["frequency"],
        facts=config["work"]["facts_source"],
        tries=config["stop_rule"]["max_tries"],
        name=line_name,
        accepted=bullet_list(q["accepted"]),
        rejected=bullet_list(q["rejected"]),
        excellent=bullet_list(q["excellent"]),
        red=RED_LINE_TEXT,
    )
    with open(os.path.join(line_dir, "brief.md"), "w", encoding="utf-8") as f:
        f.write(brief)

    acceptance = """# acceptance.md - what makes a piece pass

A stranger must be able to answer each rule yes or no, without context.

## Gate (mechanical, runs first)
Checked by `checks.json` before the judge sees anything. Fail = the exact
errors go back to the worker, up to {tries} tries.

## Accepted (all must be yes)
{accepted}

## Rejected (any yes = reject)
{rejected}

## Excellent (the judge may reward, never demand)
{excellent}

## Judge
Sees the piece, the source it was made from, and the rules above. It never
sees earlier tries, gate errors or worker notes. ACCEPT or REJECT + one
line why. Unclear verdict counts as REJECT and goes to the human queue.
""".format(tries=config["stop_rule"]["max_tries"],
           accepted=bullet_list(q["accepted"]),
           rejected=bullet_list(q["rejected"]),
           excellent=bullet_list(q["excellent"]))
    with open(os.path.join(line_dir, "acceptance.md"), "w", encoding="utf-8") as f:
        f.write(acceptance)

    checks = {
        "required": [],
        "forbidden": [],
        "length": {"min": 1},
        "numbers": {"from_source": True, "only_from_source": True,
                    "min_count": None, "allowed": []},
        "custom": None,
        "_how": ("Move rules from acceptance.md in here: quoted phrases -> required "
                 "or forbidden; word limits -> length; keep numbers.from_source true "
                 "and numbers.only_from_source true (new lines default to both). "
                 "Put numbers the piece may use without a source (a date, a count) "
                 "in numbers.allowed. A custom check is a command that reads the "
                 "piece on stdin, exit 0 = pass."),
    }
    with open(os.path.join(line_dir, "checks.json"), "w", encoding="utf-8") as f:
        json.dump(checks, f, indent=2, ensure_ascii=False)
        f.write("\n")
