import json
import os

from factorylib.runner import run_line
from tests.common import Base, read_json, write_file

WORKER_SRC = '''import sys
sys.stdin.read()
with open("calls.txt", "a") as f:
    f.write("call\\n")
print("no header, no numbers")
'''

JUDGE_SRC = '''import sys
sys.stdin.read()
with open("judge_called.txt", "w") as f:
    f.write("yes\\n")
print("ACCEPT")
'''


class StopRuleFixture(Base):
    def setUp(self):
        super().setUp()
        write_file(os.path.join(self.tmp, "worker.py"), WORKER_SRC)
        write_file(os.path.join(self.tmp, "judge.py"), JUDGE_SRC)
        config = {
            "name": "always-bad",
            "work": {"first_task": "make a piece", "frequency": "weekly",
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
                        "rejected": ["Contains the word 'no'"], "excellent": []},
            "stop_rule": {"max_tries": 3},
            "lines": {"always-bad": {"task": "make a piece",
                                     "worker_command": ["PYTHON", "worker.py"],
                                     "judge_command": ["PYTHON", "judge.py"],
                                     "max_tries": 3, "categories": [],
                                     "checks": "checks.json"}},
            "red_lines_locked": True,
        }
        with open(os.path.join(self.tmp, "factory.json"), "w", encoding="utf-8") as f:
            json.dump(config, f)
        from factorylib.project import build_state
        from factorylib.store import Store
        self.store = Store(self.tmp)
        self.store.save_state(build_state(config))
        write_file(os.path.join(self.tmp, "checks.json"),
                   json.dumps({"required": ["OK:"], "numbers": {"from_source": True}}))

class TestStopRule(StopRuleFixture):
    def test_worker_gets_exactly_max_tries_then_comes_to_you(self):
        out = []
        result = run_line(self.store, "always-bad", "sheet with 42 rows", out=out.append)
        self.assertEqual("queued", result["status"])
        self.assertEqual(3, result["attempts"])
        self.assertEqual(3, len(open(os.path.join(self.tmp, "calls.txt")).read().split()))
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "judge_called.txt")),
                         "judge must not run when the gate never passes")
        item = self.store.queue_list()[0]
        self.assertEqual("gate", item["type"])
        self.assertTrue(any("OK:" in e for e in item["gate_errors"]))
        self.assertTrue(any("42" in e for e in item["gate_errors"]),
                         "the missing source number must be in the error")

    def test_feedback_contains_exact_gate_errors(self):
        prompts = []
        real_run = run_line.__globals__["run_command"]

        def spy(cmd, stdin_text, timeout, cwd=None):
            prompts.append(stdin_text)
            return real_run(cmd, stdin_text, timeout, cwd)

        run_line.__globals__["run_command"] = spy
        try:
            run_line(self.store, "always-bad", "sheet with 42 rows", out=lambda s: None)
        finally:
            run_line.__globals__["run_command"] = real_run
        # attempt 2 and 3 must carry the exact errors from attempt 1
        self.assertIn("FEEDBACK", prompts[1])
        self.assertIn("missing required text: 'OK:'", prompts[1])
        self.assertIn("number from source missing in piece: 42", prompts[1])

    def test_state_counters_after_exhausted_retries(self):
        run_line(self.store, "always-bad", "sheet with 42 rows", out=lambda s: None)
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual(3, state["gate_attempts"])
        self.assertEqual(0, state["gate_passes"])
        self.assertEqual(2, state["retries"])
        self.assertEqual(1, state["runs"])


JUDGE_DUMP_SRC = '''import sys
with open("judge_payload.json", "w") as f:
    f.write(sys.stdin.read())
print("ACCEPT")
'''

WORKER_OK_SRC = '''import sys
sys.stdin.read()
print("OK: 42 rows checked")
'''


class TestJudgePayload(StopRuleFixture):
    """The judge receives the piece, the source and the rules - nothing else."""

    def setUp(self):
        super().setUp()
        write_file(os.path.join(self.tmp, "worker.py"), WORKER_OK_SRC)
        write_file(os.path.join(self.tmp, "judge.py"), JUDGE_DUMP_SRC)

    def test_judge_gets_work_source_and_rules_only(self):
        out = []
        result = run_line(self.store, "always-bad", "sheet with 42 rows",
                          out=out.append)
        self.assertEqual("queued", result["status"])
        payload = json.load(open(os.path.join(self.tmp, "judge_payload.json"),
                                 encoding="utf-8"))
        self.assertEqual({"work", "source", "acceptance_rules"}, set(payload),
                         "the judge sees exactly these three keys")
        self.assertEqual("sheet with 42 rows", payload["source"],
                         "the source the piece was made from")
        self.assertEqual("OK: 42 rows checked", payload["work"])
        self.assertIn("Contains the exact phrase 'OK:' at the start",
                      payload["acceptance_rules"]["accepted"])
        self.assertNotIn("FEEDBACK", json.dumps(payload),
                         "gate errors and tries never reach the judge")


class TestWorkerPrompt(StopRuleFixture):
    """The worker receives brief.md, acceptance.md, then the input last."""

    def test_first_prompt_is_brief_acceptance_input(self):
        write_file(os.path.join(self.tmp, "brief.md"), "BRIEF: make the weekly piece.")
        write_file(os.path.join(self.tmp, "acceptance.md"), "ACCEPTED: must start with OK:")
        prompts = []
        real_run = run_line.__globals__["run_command"]

        def spy(cmd, stdin_text, timeout, cwd=None):
            prompts.append(stdin_text)
            return real_run(cmd, stdin_text, timeout, cwd)

        run_line.__globals__["run_command"] = spy
        try:
            run_line(self.store, "always-bad", "sheet with 42 rows", out=lambda s: None)
        finally:
            run_line.__globals__["run_command"] = real_run
        first = prompts[0]
        self.assertTrue(first.startswith("BRIEF: make the weekly piece."), first[:200])
        self.assertLess(first.index("BRIEF:"), first.index("ACCEPTED:"),
                        "brief.md comes before acceptance.md")
        self.assertTrue(first.endswith("sheet with 42 rows"), "the input comes last")

    def test_retry_prompt_carries_previous_piece_and_exact_errors(self):
        write_file(os.path.join(self.tmp, "brief.md"), "BRIEF: make the weekly piece.")
        write_file(os.path.join(self.tmp, "acceptance.md"), "ACCEPTED: must start with OK:")
        prompts = []
        real_run = run_line.__globals__["run_command"]

        def spy(cmd, stdin_text, timeout, cwd=None):
            prompts.append(stdin_text)
            return real_run(cmd, stdin_text, timeout, cwd)

        run_line.__globals__["run_command"] = spy
        try:
            run_line(self.store, "always-bad", "sheet with 42 rows", out=lambda s: None)
        finally:
            run_line.__globals__["run_command"] = real_run
        second = prompts[1]
        self.assertIn("Your previous piece:", second)
        self.assertIn("no header, no numbers", second, "the previous piece is included")
        self.assertIn("missing required text: 'OK:'", second)
        self.assertIn("number from source missing in piece: 42", second)
        self.assertTrue(second.endswith("sheet with 42 rows"), "the input still comes last")
        self.assertGreater(second.index("Your previous piece:"), second.index("ACCEPTED:"))
