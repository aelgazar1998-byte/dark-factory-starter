"""factory.py init --answers FILE: same validation as the interview."""
import json
import os
import unittest

from factorylib.interview import load_questions, validate_answer_map
from factorylib.project import build_config

from tests.common import ANSWER_MAP, QUESTION_IDS, Base, read_json, ROOT, write_file

FACTORY = os.path.join(ROOT, "factory.py")


def answers_json(tmp, overrides=None, drop=()):
    data = {qid: ANSWER_MAP[qid] for qid in QUESTION_IDS}
    for qid in drop:
        data.pop(qid, None)
    data.update(overrides or {})
    path = os.path.join(tmp, "answers.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    return path


class ValidateAnswerMapTests(unittest.TestCase):
    def test_good_answers_pass_and_clean_strings(self):
        cleaned, errors = validate_answer_map(dict(ANSWER_MAP),
                                              load_questions(os.path.join(ROOT, "interview.json")))
        self.assertEqual(errors, [])
        self.assertEqual(set(cleaned), set(QUESTION_IDS))
        self.assertEqual(cleaned["monthly_budget"], 50.0)  # "50" -> number
        self.assertEqual(cleaned["worker_command"], ["mytool", "run", "--model", "fast", "--in", "-"])

    def test_vague_rule_refused_like_the_interview(self):
        bad = dict(ANSWER_MAP)
        bad["accepted_rules"] = "Good quality work\nNo sentence is longer than 25 words\n" \
                                "Every number from the source appears"
        _, errors = validate_answer_map(bad, load_questions(os.path.join(ROOT, "interview.json")))
        self.assertTrue(any("accepted_rules" in e and "vague" in e for e in errors))

    def test_missing_and_unknown_ids_listed(self):
        data = {k: v for k, v in ANSWER_MAP.items() if k != "max_tries"}
        data["not_a_question"] = "x"
        _, errors = validate_answer_map(data, load_questions(os.path.join(ROOT, "interview.json")))
        self.assertTrue(any("max_tries: missing answer" in e for e in errors))
        self.assertTrue(any("not_a_question" in e for e in errors))

    def test_structured_values_kept(self):
        data = dict(ANSWER_MAP)
        data["kpis"] = [{"name": "pieces", "today": 2, "target": 4}]
        cleaned, errors = validate_answer_map(data, load_questions(os.path.join(ROOT, "interview.json")))
        self.assertEqual(errors, [])
        self.assertEqual(cleaned["kpis"], [{"name": "pieces", "today": 2, "target": 4}])

    def test_old_answer_maps_without_fixed_steps_still_build(self):
        # --answers files must be complete, but build_config stays tolerant of
        # pre-fixed_steps answer maps (tests, older scripts).
        data = {k: v for k, v in ANSWER_MAP.items() if k != "fixed_steps"}
        _, errors = validate_answer_map(data, load_questions(os.path.join(ROOT, "interview.json")))
        self.assertEqual(errors, ["fixed_steps: missing answer"])
        config = build_config(data)
        self.assertEqual(config["review"]["fixed_steps"], [])


class AnswersFlagTests(Base):
    def run_init(self, path, target):
        import subprocess
        import sys
        return subprocess.run([sys.executable, FACTORY, "init", target, "--answers", path],
                              capture_output=True, text=True, cwd=ROOT)

    def test_valid_file_writes_factory(self):
        path = answers_json(self.tmp)
        proc = self.run_init(path, self.tmp)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("All 27 answers valid", proc.stdout)
        factory = read_json(os.path.join(self.tmp, "factory.json"))
        self.assertEqual(factory["review"]["fixed_steps"],
                         ["Pull the numbers from the sheet", "Put them in the template"])
        with open(os.path.join(self.tmp, "PLAN.md"), encoding="utf-8") as f:
            plan = f.read()
        self.assertIn("## Step types", plan)
        self.assertIn("SCRIPT", plan)
        self.assertIn("draft the digest", plan)       # AGENT section
        self.assertIn("anything a client sees", plan)  # HUMAN section

    def test_bad_answers_refused_and_nothing_written(self):
        path = answers_json(self.tmp, overrides={"max_tries": "99"})
        proc = self.run_init(path, self.tmp)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("refused 1 answer(s)", proc.stdout)
        self.assertIn("max_tries", proc.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "factory.json")))

    def test_missing_answer_lists_every_problem(self):
        path = answers_json(self.tmp, drop=("first_task", "kpis"))
        proc = self.run_init(path, self.tmp)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("first_task: missing answer", proc.stdout)
        self.assertIn("kpis: missing answer", proc.stdout)

    def test_invalid_json_and_bad_shape(self):
        import subprocess
        import sys
        bad = write_file(os.path.join(self.tmp, "broken.json"), "{not json")
        proc = subprocess.run([sys.executable, FACTORY, "init", self.tmp, "--answers", bad],
                              capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("not valid JSON", proc.stdout)

        arr = write_file(os.path.join(self.tmp, "arr.json"), "[1, 2]")
        proc = subprocess.run([sys.executable, FACTORY, "init", self.tmp, "--answers", arr],
                              capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("JSON object", proc.stdout)

    def test_missing_file(self):
        import subprocess
        import sys
        proc = subprocess.run([sys.executable, FACTORY, "init", self.tmp,
                               "--answers", os.path.join(self.tmp, "nope.json")],
                              capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Could not read", proc.stdout)

    def test_time_fit_warning_printed_without_changing_numbers(self):
        path = answers_json(self.tmp, overrides={"minutes_per_day": "2", "minutes_per_review": "30"})
        proc = self.run_init(path, self.tmp)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("TIME WARNING", proc.stdout)
        factory = read_json(os.path.join(self.tmp, "factory.json"))
        self.assertEqual(factory["review"]["minutes_per_day"], 2)  # not silently changed
        self.assertEqual(factory["review"]["minutes_per_review"], 30)


if __name__ == "__main__":
    unittest.main()
