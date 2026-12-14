import json
import os

import factorylib.runner as runner
from factorylib.runner import RedLineError, run_line
from tests.common import Base, read_json, write_file

GOOD_WORKER = '''import sys
sys.stdin.read()
print("OK: digest with 42 rows checked.")
'''

JUDGE_ACCEPT = '''import sys
sys.stdin.read()
print("ACCEPT - fine by me")
'''


class RedLineFixture(Base):
    def setUp(self):
        super().setUp()
        write_file(os.path.join(self.tmp, "worker.py"), GOOD_WORKER)
        write_file(os.path.join(self.tmp, "judge.py"), JUDGE_ACCEPT)
        write_file(os.path.join(self.tmp, "checks.json"),
                   json.dumps({"required": ["OK:"], "numbers": {"from_source": True}}))
        self.config = {
            "name": "pub", "work": {"first_task": "publish digest", "frequency": "weekly",
                                    "facts_source": "a sheet with 42 rows"},
            "target": {"kpis": [{"name": "pieces", "today": 0, "target": 5}],
                       "result_7d": "x", "result_30d": "x", "result_90d": "x"},
            "models": {"ai_tool": "demo", "worker_model": "fake", "judge_model": "fake",
                       "worker_command": ["PYTHON", "worker.py"],
                       "judge_command": ["PYTHON", "judge.py"], "monthly_budget": 0},
            "access": {"may_read": ["."], "may_write": ["."]},
            "review": {"run_without_you": ["x"], "needs_you": ["y"],
                       "minutes_per_day": 10, "minutes_per_review": 5,
                       "pieces_per_week": 2, "review_target_pct": 5},
            "quality": {"accepted": ["Contains the exact phrase 'OK:' at the start"],
                        "rejected": [], "excellent": []},
            "stop_rule": {"max_tries": 3},
            "lines": {"pub": {"task": "publish digest",
                              "worker_command": ["PYTHON", "worker.py"],
                              "judge_command": ["PYTHON", "judge.py"],
                              "max_tries": 3, "categories": ["publish"],
                              "checks": "checks.json"}},
            "red_lines_locked": True,
        }
        with open(os.path.join(self.tmp, "factory.json"), "w", encoding="utf-8") as f:
            json.dump(self.config, f)
        from factorylib.project import build_state
        from factorylib.store import Store
        self.store = Store(self.tmp)
        self.store.save_state(build_state(self.config))

class TestRedLines(RedLineFixture):
    def test_judge_accept_is_not_enough_for_a_red_line(self):
        out = []
        result = run_line(self.store, "pub", "sheet with 42 rows", out=out.append)
        self.assertEqual("queued", result["status"])
        item = self.store.queue_list()[0]
        self.assertEqual("redline", item["type"])
        self.assertEqual("ACCEPT", item["verdict"])
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual(0, state["accepted"],
                         "red-line pieces never count as accepted without the human")

    def test_human_can_approve_a_red_line_piece(self):
        result = run_line(self.store, "pub", "sheet with 42 rows", out=lambda s: None)
        item = self.store.queue_list()[0]
        self.store.queue_resolve(item["id"], "approve")
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual(1, state["accepted"])
        self.assertEqual([], self.store.queue_list())

    def test_no_setting_can_disable_red_lines(self):
        config = read_json(os.path.join(self.tmp, "factory.json"))
        config["red_lines_disabled"] = True
        with open(os.path.join(self.tmp, "factory.json"), "w", encoding="utf-8") as f:
            json.dump(config, f)
        with self.assertRaises(RedLineError):
            run_line(self.store, "pub", "sheet with 42 rows", out=lambda s: None)

    def test_cli_run_refuses_when_red_lines_disabled(self):
        import subprocess
        import sys
        config = read_json(os.path.join(self.tmp, "factory.json"))
        config["red_lines_disabled"] = True
        with open(os.path.join(self.tmp, "factory.json"), "w", encoding="utf-8") as f:
            json.dump(config, f)
        factory_py = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "factory.py")
        proc = subprocess.run([sys.executable, factory_py, "run", "pub", "-", "--dir", self.tmp],
                              input="sheet with 42 rows", capture_output=True, text=True,
                              timeout=60, shell=False)
        self.assertEqual(2, proc.returncode)
        self.assertIn("REFUSED", proc.stdout + proc.stderr)

    def test_verdict_parsing_defaults_to_reject(self):
        self.assertEqual("ACCEPT", runner.parse_verdict("I ACCEPT this piece")[0])
        self.assertEqual("REJECT", runner.parse_verdict("REJECT: too long")[0])
        verdict, reason = runner.parse_verdict("looks fine to me")
        self.assertEqual("REJECT", verdict)
        self.assertIn("unclear", reason.lower())


class TestStreakNeedsAHuman(RedLineFixture):
    """Only pieces a human reviewed and approved count for the streak."""

    def test_auto_accepted_piece_does_not_lift_the_streak(self):
        state = read_json(os.path.join(self.tmp, "state.json"))
        state["level_index"] = 1  # review at 50%: run 1 is not sampled
        state["review_pct"] = 50
        self.store.save_state(state)
        result = run_line(self.store, "pub", "sheet with 42 rows",
                          out=lambda s: None, categories=[])
        self.assertEqual("accepted", result["status"])
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual(1, state["accepted"])
        self.assertEqual(0, state["streak"],
                         "streak only moves when a human approves")
        self.assertEqual(50, state["review_pct"])
        self.assertEqual([], self.store.queue_list())

    def test_human_approval_lifts_the_streak(self):
        run_line(self.store, "pub", "sheet with 42 rows",
                 out=lambda s: None, categories=[])
        item = self.store.queue_list()[0]
        self.store.queue_resolve(item["id"], "approve")
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual(1, state["streak"])
