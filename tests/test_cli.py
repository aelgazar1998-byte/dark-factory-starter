import os
import shutil
import subprocess
import sys
import tempfile

from factorylib.runner import run_line
from tests.common import GOOD_ANSWERS, Base, answers_stdin, read_json, write_file

FACTORY_PY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "factory.py")


def cli(args, stdin=None, cwd=None):
    return subprocess.run([sys.executable, FACTORY_PY] + args, input=stdin,
                          capture_output=True, text=True, timeout=120,
                          cwd=cwd, shell=False)


def rmtree_later(path):
    shutil.rmtree(path, ignore_errors=True)


class TestCli(Base):
    def test_init_from_stdin_writes_the_factory(self):
        tmp = tempfile.mkdtemp(prefix="cli-init-")
        self.addCleanup(rmtree_later, tmp)
        proc = cli(["init", tmp], stdin=answers_stdin(GOOD_ANSWERS))
        self.assertEqual(0, proc.returncode, proc.stderr[-2000:])
        for path in ("factory.json", "FACTORY.md", "PLAN.md",
                     os.path.join("lines", "weekly-digest", "brief.md"),
                     os.path.join("lines", "weekly-digest", "acceptance.md"),
                     os.path.join("lines", "weekly-digest", "checks.json")):
            self.assertTrue(os.path.exists(os.path.join(tmp, path)), path)

    def test_demo_runs_the_full_flow_without_ai(self):
        tmp = tempfile.mkdtemp(prefix="cli-demo-")
        self.addCleanup(rmtree_later, tmp)
        proc = cli(["demo"], cwd=tmp)
        self.assertEqual(0, proc.returncode, proc.stderr[-2000:])
        self.assertIn("DEMO OK", proc.stdout)
        self.assertIn("retry", proc.stdout)

    def test_queue_approve_and_reject(self):
        self.build_factory()
        run_line(self.store, "weekly-digest", "sheet with 7 rows",
                 out=lambda s: None, categories=[])
        self.assertEqual(1, len(self.store.queue_list()))

        proc = cli(["queue", "--dir", self.tmp])
        self.assertEqual(0, proc.returncode)
        self.assertIn("q0001", proc.stdout)

        item = self.store.queue_list()[0]
        judge_rejected = item["type"] == "reject"

        proc = cli(["reject", item["id"], "--dir", self.tmp])
        self.assertEqual(2, proc.returncode, "reject without a reason must fail")
        self.assertIn("reason", (proc.stdout + proc.stderr).lower())

        proc = cli(["reject", item["id"], "--reason", "wrong numbers for 7 rows",
                    "--dir", self.tmp])
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertEqual([], self.store.queue_list())
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertTrue(state["proposals"], "the reason is saved as a rule proposal")
        self.assertEqual("wrong numbers for 7 rows", state["proposals"][-1]["reason"])
        if judge_rejected:
            self.assertEqual(0, state["overturned"], "rejecting a judge-rejected piece is not an overturn")
        # approving later would have counted as accepted; rejection counts as human reject
        self.assertEqual(1, state["rejected_by_human"])

    def test_rejecting_a_reviewed_accept_is_an_overturn(self):
        self.build_factory()
        item = self.store.queue_add({"line": "weekly-digest", "type": "review",
                                     "verdict": "ACCEPT", "piece": "piece text",
                                     "categories": [], "note": "sampled"})
        state = read_json(os.path.join(self.tmp, "state.json"))
        state["level_index"] = 1  # review already at 50%
        state["review_pct"] = 50
        self.store.save_state(state)

        proc = cli(["reject", item["id"], "--reason", "the 12 row total was wrong",
                    "--dir", self.tmp])
        self.assertEqual(0, proc.returncode)
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual(1, state["overturned"])
        self.assertEqual(0, state["level_index"])
        self.assertEqual(100, state["review_pct"], "one overturn moves review back a level")

    def test_approve_counts_as_accepted_and_lifts_streak(self):
        self.build_factory()
        item = self.store.queue_add({"line": "weekly-digest", "type": "review",
                                     "verdict": "ACCEPT", "piece": "piece text",
                                     "categories": [], "note": "sampled"})
        proc = cli(["approve", item["id"], "--dir", self.tmp])
        self.assertEqual(0, proc.returncode)
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual(1, state["accepted"])
        self.assertEqual(1, state["streak"])
        self.assertGreater(state["human_minutes"], 0)

    def test_status_shows_kpis_pass_rate_autonomy_and_minutes(self):
        self.build_factory()
        run_line(self.store, "weekly-digest", "sheet with 7 rows",
                 out=lambda s: None, categories=[])
        proc = cli(["status", "--dir", self.tmp])
        self.assertEqual(0, proc.returncode)
        out = proc.stdout
        self.assertIn("digests per week", out)
        self.assertIn("2 -> 4", out)
        self.assertIn("gate pass rate", out)
        self.assertIn("Review level: 100%", out)
        self.assertIn("Human minutes used", out)
        self.assertIn("Queue: 1 pending", out)

    def test_unknown_line_is_a_clean_error(self):
        self.build_factory()
        proc = cli(["run", "nope", "-", "--dir", self.tmp], stdin="x")
        self.assertNotEqual(0, proc.returncode)
        self.assertIn("unknown line", proc.stdout + proc.stderr)


ROOT = os.path.dirname(FACTORY_PY)


class TestOverturn(Base):
    """factory.py overturn FILE --reason: an auto-accepted piece found wrong."""
    def test_overturn_moves_review_back_and_files_the_reason(self):
        self.build_factory()
        outdir = os.path.join(self.tmp, "lines", "weekly-digest", "out")
        os.makedirs(outdir, exist_ok=True)
        path = write_file(os.path.join(outdir, "piece.md"), "accepted piece text")
        state = read_json(os.path.join(self.tmp, "state.json"))
        state["level_index"] = 1  # review had stepped down to 50%
        state["review_pct"] = 50
        self.store.save_state(state)

        proc = cli(["overturn", path, "--reason", "the 42 figure was wrong",
                    "--dir", self.tmp])
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertFalse(os.path.exists(path), "the piece leaves out/")
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual(1, state["overturned"])
        self.assertEqual(0, state["level_index"], "review goes back a level")
        self.assertEqual(100, state["review_pct"])
        self.assertEqual("the 42 figure was wrong", state["proposals"][-1]["reason"])

    def test_overturn_refuses_files_outside_lines_out(self):
        self.build_factory()
        proc = cli(["overturn", os.path.join(self.tmp, "factory.json"),
                    "--reason", "x", "--dir", self.tmp])
        self.assertNotEqual(0, proc.returncode)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "factory.json")),
                        "a refusal must not delete anything")
        stray = write_file(os.path.join(self.tmp, "lines", "stray.md"), "x")
        proc = cli(["overturn", stray, "--reason", "x", "--dir", self.tmp])
        self.assertNotEqual(0, proc.returncode)

    def test_overturn_is_in_the_cli_help(self):
        self.assertIn("overturn", cli(["--help"]).stdout)


class TestKpi(Base):
    """factory.py kpi "<name>" <value>: record one real KPI measurement."""

    def test_status_shows_not_measured_yet_until_kpi_records(self):
        self.build_factory()
        proc = cli(["status", "--dir", self.tmp])
        self.assertEqual(0, proc.returncode)
        self.assertIn("digests per week: 2 -> 4 (not measured yet)", proc.stdout)
        self.assertIn("minutes per piece: 15 -> 3 (not measured yet)", proc.stdout)
        self.assertNotIn("(measured:", proc.stdout,
                         "nobody measured anything - status must not invent a value")

        proc = cli(["kpi", "digests per week", "3", "--dir", self.tmp])
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual(3, state["kpi_current"]["digests per week"])

        proc = cli(["status", "--dir", self.tmp])
        self.assertIn("digests per week: 2 -> 4 (measured: 3)", proc.stdout)
        self.assertIn("minutes per piece: 15 -> 3 (not measured yet)", proc.stdout)

    def test_kpi_accepts_decimal_values(self):
        self.build_factory()
        proc = cli(["kpi", "minutes per piece", "12.5", "--dir", self.tmp])
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        proc = cli(["status", "--dir", self.tmp])
        self.assertIn("minutes per piece: 15 -> 3 (measured: 12.5)", proc.stdout)

    def test_kpi_refuses_unknown_name_and_non_numeric_value(self):
        self.build_factory()
        proc = cli(["kpi", "no such kpi", "1", "--dir", self.tmp])
        self.assertEqual(2, proc.returncode)
        self.assertIn("no such kpi", proc.stdout)
        self.assertIn("digests per week", proc.stdout, "names the KPIs it tracks")
        proc = cli(["kpi", "digests per week", "many", "--dir", self.tmp])
        self.assertEqual(2, proc.returncode)
        self.assertIn("number", proc.stdout)
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual({}, state.get("kpi_current"), "nothing recorded on refusal")

    def test_kpi_is_in_the_cli_help(self):
        self.assertIn("kpi", cli(["--help"]).stdout)


class TestGateCmd(Base):
    """factory.py gate <checks> <piece> <source>: the gate without a worker."""

    def test_gate_passes_a_clean_piece_and_fails_an_invented_number(self):
        self.build_factory()
        write_file(os.path.join(self.tmp, "piece.md"), "Digest: 42 rows")
        write_file(os.path.join(self.tmp, "invented.md"), "Digest: 43 rows")
        write_file(os.path.join(self.tmp, "source.md"), "sheet with 42 rows")
        proc = cli(["gate", "lines/weekly-digest/checks.json", "piece.md",
                    "source.md", "--dir", self.tmp])
        self.assertEqual(0, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("GATE PASS", proc.stdout)

        proc = cli(["gate", "lines/weekly-digest/checks.json", "invented.md",
                    "source.md", "--dir", self.tmp])
        self.assertEqual(1, proc.returncode, proc.stdout + proc.stderr)
        self.assertIn("GATE FAIL", proc.stdout)
        self.assertIn("number 43 is not in the source", proc.stdout)

    def test_gate_reports_missing_files_as_usage_error(self):
        self.build_factory()
        proc = cli(["gate", "lines/weekly-digest/checks.json", "nope.md",
                    "also-nope.md", "--dir", self.tmp])
        self.assertEqual(2, proc.returncode)
        self.assertIn("Could not read", proc.stdout + proc.stderr)
        proc = cli(["gate", "missing-checks.json", "nope.md", "also-nope.md",
                    "--dir", self.tmp])
        self.assertEqual(2, proc.returncode)

    def test_gate_is_in_the_cli_help(self):
        self.assertIn("gate", cli(["--help"]).stdout)


class TestDemoLeavesNothing(Base):
    def test_demo_uses_a_temporary_folder(self):
        tmp = tempfile.mkdtemp(prefix="demo-cwd-")
        self.addCleanup(rmtree_later, tmp)
        proc = cli(["demo"], cwd=tmp)
        self.assertEqual(0, proc.returncode, proc.stderr[-2000:])
        self.assertIn("DEMO OK", proc.stdout)
        self.assertFalse(os.path.exists(os.path.join(tmp, "demo-run")),
                         "the demo must not write into the current folder")

    def test_repo_ships_no_generated_state(self):
        self.assertFalse(os.path.exists(os.path.join(ROOT, "demo-run")))
        for name in ("ad-copy-variations", "invoice-data-extraction",
                     "weekly-sales-report"):
            self.assertFalse(os.path.exists(os.path.join(ROOT, "examples", name,
                                                         "state.json")),
                             name)
