"""The tools/ folder: paths fixed, all checks green."""
import atexit
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
sys.path.insert(0, TOOLS)

import bill_report   # noqa: E402
import check_numbers  # noqa: E402
import prefix_diff   # noqa: E402

PY = sys.executable


def _purge_pycache():
    for base in (ROOT, TOOLS):
        shutil.rmtree(os.path.join(base, "__pycache__"), ignore_errors=True)


atexit.register(_purge_pycache)


def run_tool(args, cwd=TOOLS):
    return subprocess.run([PY] + args, cwd=cwd, capture_output=True, text=True)


class PricesTests(unittest.TestCase):
    def test_prices_file_valid(self):
        data = bill_report.load_prices(os.path.join(TOOLS, "prices.json"))
        self.assertTrue(data.get("fetched"))
        for key, row in data["models"].items():
            self.assertEqual(len(row), 5, key)
            for v in row:
                self.assertGreater(v, 0, key)

    def test_prices_bad_shape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = os.path.join(tmp, "bad.json")
            with open(bad, "w", encoding="utf-8") as fh:
                json.dump({"models": {"x": [1, 2, 3]}}, fh)
            with self.assertRaises(ValueError):
                bill_report.load_prices(bad)


class BillReportTests(unittest.TestCase):
    def setUp(self):
        self.prices = bill_report.load_prices(os.path.join(TOOLS, "prices.json"))

    def test_match_price_longest_prefix(self):
        models = self.prices["models"]
        self.assertEqual(bill_report.match_price("claude-opus-5-5", models),
                         "claude-opus-5-5")
        self.assertEqual(bill_report.match_price("claude-opus-5-5-20261101", models),
                         "claude-opus-5-5")
        self.assertIsNone(bill_report.match_price("mystery-model-x", models))

    def test_scan_logs_never_store_message_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "session.jsonl")
            good = {"type": "assistant",
                    "timestamp": "2026-12-01T10:00:00.000Z",
                    "message": {"id": "msg_a", "model": "claude-opus-5-5",
                                "text": "SHOULD NOT BE STORED",
                                "usage": {"input_tokens": 100,
                                          "cache_creation_input_tokens": 50,
                                          "cache_read_input_tokens": 900,
                                          "output_tokens": 10}}}
            dup = dict(good, message=dict(good["message"], id="msg_a",
                                          usage=dict(good["message"]["usage"],
                                                     output_tokens=25)))
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(good) + "\n")
                fh.write(json.dumps(dup) + "\n")
                fh.write("this is not json at all\n")
            msgs, files = bill_report.scan_logs(tmp, 30)
            self.assertEqual(files, 1)
            self.assertEqual(len(msgs), 1)
            self.assertEqual(msgs["msg_a"]["out"], 25)
            self.assertNotIn("SHOULD NOT BE STORED", json.dumps(msgs))

    def test_sample_csv_and_cli(self):
        rows = bill_report.rows_from_csv(os.path.join(TOOLS, "sample_usage.csv"),
                                         self.prices)
        self.assertEqual(len(rows), 3)
        self.assertAlmostEqual(sum(r["cost"] for r in rows), 13.892290, places=5)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "usage.csv")
            proc = run_tool(["bill_report.py", "--sample", "--csv", out])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("TOTAL", proc.stdout)
            with open(out, encoding="utf-8") as fh:
                self.assertIn("cost_usd", fh.read().splitlines()[0])
        proc = run_tool(["bill_report.py", "--prices", "no_such_file.json"])
        self.assertEqual(proc.returncode, 2)


class PrefixDiffTests(unittest.TestCase):
    def test_date_and_id_samples_detected(self):
        for stem in ("prompt_date", "prompt_id"):
            a = prefix_diff.read_file(os.path.join(TOOLS, "samples", stem + "_a.txt"))
            b = prefix_diff.read_file(os.path.join(TOOLS, "samples", stem + "_b.txt"))
            r = prefix_diff.analyze(a, b)
            self.assertFalse(r["identical"], stem)
            self.assertTrue(r["cause"], stem)

    def test_appended_and_reorder_detected(self):
        self.assertIn("reorder", prefix_diff.analyze("one\ntwo\n", "two\none\n")["cause"])
        self.assertIn("appended", prefix_diff.analyze("alpha\n", "alpha\nbeta\n")["cause"])

    def test_cli_exit_codes(self):
        ok = run_tool(["prefix_diff.py", "samples/prompt_date_a.txt",
                       "samples/prompt_date_b.txt"])
        self.assertEqual(ok.returncode, 0)
        self.assertIn("First difference", ok.stdout)
        bad = run_tool(["prefix_diff.py", "no_such_a.txt", "no_such_b.txt"])
        self.assertEqual(bad.returncode, 2)


class CheckNumbersTests(unittest.TestCase):
    def test_decline_wording_and_old_rows(self):
        source = ("metric,value,period,status\n"
                  "decline_pct,-67.4,2026-11,\n"
                  "revenue,1234.5,2026-10,old\n")
        values, usable = check_numbers.load_source_str(source)
        hits, misses = check_numbers.check("a decline of 67.4% versus last month", values)
        self.assertEqual((len(hits), len(misses)), (1, 0))
        hits, misses = check_numbers.check("revenue was 1234.5", values)
        self.assertEqual((len(hits), len(misses)), (0, 1))
        self.assertEqual(usable, 1)

    def test_samples_end_to_end_and_cli(self):
        src = os.path.join(TOOLS, "samples", "teashop_source.csv")
        with open(src, encoding="utf-8") as fh:
            values, _ = check_numbers.load_source_str(fh.read())
        with open(os.path.join(TOOLS, "samples", "teashop_draft_good.md"),
                  encoding="utf-8") as fh:
            hits, misses = check_numbers.check(fh.read(), values)
        self.assertEqual(len(misses), 0)
        good = run_tool(["check_numbers.py", "samples/teashop_draft_good.md",
                         "samples/teashop_source.csv"])
        self.assertEqual(good.returncode, 0)
        self.assertIn("PASS", good.stdout)
        bad = run_tool(["check_numbers.py", "samples/teashop_draft_bad.md",
                        "samples/teashop_source.csv"])
        self.assertEqual(bad.returncode, 1)
        self.assertIn("FAIL", bad.stdout)
        missing = run_tool(["check_numbers.py"])
        self.assertEqual(missing.returncode, 2)


class ToolsSupportFilesTests(unittest.TestCase):
    def read(self, *parts):
        with open(os.path.join(TOOLS, *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_calculator_offline_single_page(self):
        html = self.read("calculator.html")
        self.assertIn('charset="utf-8"', html)
        self.assertIn("function estimate", html)
        self.assertNotIn('src="http', html)
        self.assertNotIn('href="http', html)

    def test_lean_setup_ten_points(self):
        lean = self.read("templates", "LEAN_SETUP.md")
        self.assertEqual(len(re.findall(r"^\d+\.\s+\*\*", lean, re.M)), 10)
        self.assertGreaterEqual(lean.lower().count("undo"), 10)

    def test_experiment_files(self):
        results = json.loads(self.read("experiment", "results.json"))
        self.assertEqual(len(results["arms"]), 3)
        self.assertEqual(sum(a["runs"] for a in results["arms"].values()), 54)
        self.assertIn("54 runs", self.read("experiment", "RESULTS.md"))

    def test_readme_points_at_tools(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            readme = fh.read().lower()
        for needle in ("tools/bill_report.py", "tools/check_numbers.py",
                       "tools/prefix_diff.py", "calculator.html"):
            self.assertIn(needle, readme)


class NoPrivateDataTests(unittest.TestCase):
    """Generic privacy guard. The repo is shared with strangers, so this test
    lists no private words at all - not even split into pieces. It derives
    the one thing every leaked private path has in common (the home
    directory) from the machine it runs on."""

    def test_no_home_directory_paths_anywhere(self):
        home = os.path.expanduser("~")
        self.assertTrue(home, "this machine has no home directory?")
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for name in files:
                if not name.endswith((".py", ".md", ".json", ".csv", ".html",
                                      ".txt", ".jsonl")):
                    continue
                path = os.path.join(base, name)
                with open(path, encoding="utf-8", errors="ignore") as fh:
                    content = fh.read()
                self.assertNotIn(home.lower(), content.lower(), path)


if __name__ == "__main__":
    unittest.main()


class BillByKindTests(BillReportTests):
    """The bill by line: cache reads, cache writes, output, input (USD+share),
    for all models and for the most expensive one, then 'Largest line: ...'.
    No message ids, no full home path."""

    def test_kind_costs_split_sums_to_the_total(self):
        rec = {"input": 1000, "cw5": 500, "cw1": 0, "cr": 9000, "out": 100}
        p = self.prices["models"]["claude-opus-5-5"]
        kc = bill_report.kind_costs(rec, p)
        self.assertEqual(["cache reads", "cache writes", "output", "input"],
                         list(kc))
        self.assertAlmostEqual(sum(kc.values()), bill_report.cost_of(rec, p),
                               places=12)

    def test_sample_prints_largest_line_without_ids_or_home_path(self):
        proc = run_tool(["bill_report.py", "--sample"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        low = proc.stdout.lower()
        self.assertIn("largest line", low)
        self.assertIn("cache reads", low)
        self.assertIn("cache writes", low)
        self.assertNotIn("msg_", proc.stdout, "no message ids in the report")
        self.assertNotIn(os.path.expanduser("~"), proc.stdout,
                         "no full home path in the report")

    def test_home_paths_are_shortened(self):
        home = os.path.expanduser("~")
        self.assertEqual("~/logs", bill_report.shorten_path(os.path.join(home, "logs")))
        self.assertEqual("~/", bill_report.shorten_path(home))
        self.assertEqual("/tmp/x", bill_report.shorten_path("/tmp/x"))


class ExperimentArmOrderTests(unittest.TestCase):
    """Arms everywhere in this order: 1 full setup, 2 lean context,
    3 cheap worker + gate + review. Arm 2 was added after seeing the others."""

    def read(self, *parts):
        with open(os.path.join(TOOLS, *parts), encoding="utf-8") as fh:
            return fh.read()

    def test_results_json_arm_order_and_note(self):
        results = json.loads(self.read("experiment", "results.json"))
        keys = list(results["arms"])
        self.assertEqual(3, len(keys))
        self.assertIn("full_setup", keys[0])
        self.assertIn("lean_context", keys[1])
        self.assertIn("gate", keys[2])
        self.assertIn("arm 2 was added after seeing", results["note"].lower())

    def test_results_md_arm_order(self):
        md = self.read("experiment", "RESULTS.md")
        self.assertLess(md.index("Arm 1"), md.index("Arm 2"))
        self.assertLess(md.index("Arm 2"), md.index("Arm 3"))
        self.assertIn("added after", md)
        self.assertIn("lean context", md.split("Arm 2")[1][:300].lower())


class ShippedToolsCompletenessTests(unittest.TestCase):
    """Everything useful lives in this repo and is linked."""

    def test_pieces_are_present_and_linked(self):
        for rel in ("docs/LADDER.md", "tools/templates/TASK.md",
                    "tools/bill_report.py", "tools/prefix_diff.py",
                    "tools/check_numbers.py", "tools/calculator.html",
                    "tools/templates/LEAN_SETUP.md", "tools/experiment/RESULTS.md"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, rel)), rel)
        with open(os.path.join(ROOT, "docs", "LADDER.md"), encoding="utf-8") as fh:
            ladder = fh.read()
        self.assertIn("7 stages", ladder)
        self.assertNotIn("templates/TASK.md", ladder.replace("tools/templates/TASK.md", ""))
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            readme = fh.read().lower()
        self.assertIn("docs/ladder.md", readme)
        self.assertIn("tools/templates/task.md", readme)
        self.assertNotIn("ai-bill", readme, "no external repo named")
