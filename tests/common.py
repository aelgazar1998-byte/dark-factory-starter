import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from factorylib.interview import Interview, load_questions  # noqa: E402
from factorylib.project import build_config, write_outputs  # noqa: E402
from factorylib.store import Store  # noqa: E402

INTERVIEW_JSON = os.path.join(ROOT, "interview.json")

# One answer per question, in interview.json order.
GOOD_ANSWERS = [
    "Write product descriptions\nReply to supplier emails",   # weekly_manual
    "Weekly digest",                                           # first_task
    "weekly",                                                  # frequency
    "the supplier sheet at inputs/sheet.md",                   # facts_source
    "All 4 digests produced and reviewed by me",               # result_7d
    "Review down to every second piece",                       # result_30d
    "Review at 10 percent, exceptions only",                   # result_90d
    "digests per week | 2 | 4\nminutes per piece | 15 | 3",    # kpis
    "claude code",                                             # ai_tool
    "fast model",                                              # worker_model
    "big model",                                               # judge_model
    "mytool run --model fast --in -",                          # worker_command
    "mytool run --model big --judge -",                        # judge_command
    "50",                                                      # monthly_budget
    "inputs/",                                                 # may_read
    "lines/weekly-digest/out/",                                # may_write
    "draft the digest\ncheck numbers against the sheet",       # run_without_you
    "anything a client sees",                                  # needs_you
    "Pull the numbers from the sheet\nPut them in the template",  # fixed_steps
    "30",                                                      # minutes_per_day
    "5",                                                       # minutes_per_review
    "4",                                                       # pieces_per_week
    "10",                                                      # review_target_pct
    "Contains the exact phrase 'Digest:' at the start\n"
    "No sentence is longer than 25 words\n"
    "Every number from the source appears in the text",        # accepted_rules
    "Contains the word 'guaranteed'\n"
    "Mentions a number that is not in the source\n"
    "Is longer than 500 words",                                # rejected_rules
    "The first sentence states the main benefit\n"
    "At least one number appears in each third of the text\n"
    "The last sentence is one clear next step",                # excellent_rules
    "3",                                                       # max_tries
]

QUESTION_IDS = [q["id"] for q in load_questions(INTERVIEW_JSON)]
ANSWER_MAP = dict(zip(QUESTION_IDS, GOOD_ANSWERS))

# Question ids whose answers span multiple lines (terminated by an empty line
# when typed or piped).
MULTI_LINE_IDS = {q["id"] for q in load_questions(INTERVIEW_JSON)
                  if q["validation"]["type"] in ("list", "paths", "kpis", "rules")}


def answers_stdin(values):
    """Serialize scripted answers the way the CLI interview reads them."""
    return "\n".join(flatten_answers(values)) + "\n"


def flatten_answers(values):
    """The exact stdin lines for a full scripted interview."""
    lines = []
    for qid, value in zip(QUESTION_IDS, values):
        for part in value.split("\n"):
            lines.append(part)
        if qid in MULTI_LINE_IDS:
            lines.append("")
    return lines


def feed_lines(lines):
    """An input_fn that returns the next stdin line, then EOF."""
    items = iter(lines)

    def input_fn(_prompt=""):
        try:
            return next(items)
        except StopIteration:
            raise EOFError
    return input_fn


def feed(*values):
    """An input_fn that returns scripted whole answers, then EOF."""
    items = iter(values)

    def input_fn(_prompt=""):
        try:
            return next(items)
        except StopIteration:
            raise EOFError
    return input_fn


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="factory-test-")
        self.addCleanup(self.nuke)
        self.store = Store(self.tmp)
        # Scripted answers are not a terminal: same result from a real shell,
        # an agent or CI.
        stdin = mock.patch("sys.stdin", io.StringIO())
        stdin.start()
        self.addCleanup(stdin.stop)

    def nuke(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build_factory(self, answers=None):
        if answers is None:
            answers = dict(ANSWER_MAP)
        config = build_config(answers)
        write_outputs(self.tmp, config)
        return config

    def full_interview(self, answers=None):
        values = list(answers or GOOD_ANSWERS)
        out = []
        iv = Interview(INTERVIEW_JSON, out=out.append,
                       input_fn=feed_lines(flatten_answers(values)))
        result = iv.run(self.tmp)
        return result, "\n".join(out)


def write_file(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
