"""The three shipped examples run end-to-end with the deterministic worker/judge."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "examples")
PY = sys.executable
FACTORY = os.path.join(ROOT, "factory.py")

CASES = [
    ("weekly-sales-report", "week-2026-11-30.md", "week-2026-12-07-pending.md",
     "forbidden text present"),
    ("ad-copy-variations", "product-tagine.md", "product-tagine-badcopy.md",
     "forbidden text present"),
    ("invoice-data-extraction", "invoice-AC-2026-0117.md",
     "invoice-AC-2026-0121-discount.md", "number from source missing"),
]


# The invented-number proof for each example: a worker output (drafts/) whose
# number exists nowhere in the source - only_from_source must refuse it.
DRAFTS = {
    "weekly-sales-report": ("invented-forecast.md", "1720"),
    "invoice-data-extraction": ("invented-discount.md", "320"),
    "ad-copy-variations": ("invented-price.md", "149"),
}


def run(args, cwd):
    return subprocess.run([PY, FACTORY] + args, cwd=cwd,
                          capture_output=True, text=True)


class ExampleTests(unittest.TestCase):
    def copy_example(self, name):
        tmp = tempfile.mkdtemp(prefix="example-test-")
        self.addCleanup(shutil.rmtree, tmp, True)
        src = os.path.join(EXAMPLES, name)
        for entry in os.listdir(src):
            s = os.path.join(src, entry)
            d = os.path.join(tmp, entry)
            (shutil.copytree if os.path.isdir(s) else shutil.copyfile)(s, d)
        return tmp

    def queue_items(self, tmp):
        proc = run(["queue", "--dir", tmp], cwd=ROOT)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc.stdout

    def test_examples_complete(self):
        self.assertEqual(len([n for n in os.listdir(EXAMPLES)
                              if os.path.isdir(os.path.join(EXAMPLES, n))]), 3)
        for name, _good, _bad, _err in CASES:
            d = os.path.join(EXAMPLES, name)
            for fname in ("answers.json", "factory.json", "FACTORY.md",
                          "PLAN.md", "worker.py", "judge.py", "README.md"):
                self.assertTrue(os.path.isfile(os.path.join(d, fname)),
                                os.path.join(name, fname))
            answers = json.load(open(os.path.join(d, "answers.json"),
                                     encoding="utf-8"))
            self.assertEqual(len(answers), 27)
            self.assertIn("fixed_steps", answers)

    def test_good_input_reaches_review_and_approve(self):
        for name, good, _bad, _err in CASES:
            tmp = self.copy_example(name)
            proc = run(["run", name, os.path.join(tmp, "inputs", good), "--dir", tmp],
                       cwd=ROOT)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("JUDGE ACCEPTED - review", proc.stdout, name)
            self.assertIn("sampled for review at 100%", self.queue_items(tmp))
            queue = sorted(os.listdir(os.path.join(tmp, "queue")))
            item_id = queue[0].rsplit(".", 1)[0]
            self.assertEqual(run(["approve", item_id, "--dir", tmp],
                                 cwd=ROOT).returncode, 0)
            status = run(["status", "--dir", tmp], cwd=ROOT).stdout
            self.assertIn("Review level: 100%", status, name)
            self.assertIn("streak 1", status, name)

    def test_bad_input_fails_gate_into_queue(self):
        for name, _good, bad, err in CASES:
            tmp = self.copy_example(name)
            proc = run(["run", name, os.path.join(tmp, "inputs", bad), "--dir", tmp],
                       cwd=ROOT)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("GATE FAILED after 3 tries", proc.stdout, name)
            self.assertIn(err, proc.stdout, name)
            self.assertIn("[gate]", self.queue_items(tmp))

    def test_checks_use_only_from_source(self):
        for name, _good, _bad, _err in CASES:
            path = os.path.join(EXAMPLES, name, "lines", name, "checks.json")
            with open(path, encoding="utf-8") as f:
                checks = json.load(f)
            self.assertTrue(checks["numbers"]["from_source"], name)
            self.assertTrue(checks["numbers"]["only_from_source"], name)

    def test_invented_number_draft_fails_the_gate(self):
        for name, good, _bad, _err in CASES:
            draft, invented = DRAFTS[name]
            tmp = self.copy_example(name)
            proc = run(["gate", os.path.join("lines", name, "checks.json"),
                        os.path.join("drafts", draft),
                        os.path.join("inputs", good), "--dir", tmp], cwd=ROOT)
            self.assertEqual(1, proc.returncode, name + ": " + proc.stdout)
            self.assertIn("GATE FAIL", proc.stdout, name)
            self.assertIn("number %s is not in the source" % invented,
                          proc.stdout, name)
            self.assertNotIn("JUDGE", proc.stdout, name)

    def test_plan_marks_step_types(self):
        for name, _good, _bad, _err in CASES:
            with open(os.path.join(EXAMPLES, name, "PLAN.md"),
                      encoding="utf-8") as f:
                plan = f.read()
            self.assertIn("## Step types", plan, name)
            for word in ("SCRIPT", "AGENT", "HUMAN"):
                self.assertIn(word, plan, name)


if __name__ == "__main__":
    unittest.main()
