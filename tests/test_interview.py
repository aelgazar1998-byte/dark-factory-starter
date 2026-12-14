import os
import unittest

from factorylib.interview import Interview, fit_proposal, validate_answer, validate_rule
from factorylib.project import build_config
from tests.common import (ANSWER_MAP, GOOD_ANSWERS, Base, INTERVIEW_JSON,
                          feed_lines, flatten_answers, read_json)


class TestQuestionShape(unittest.TestCase):
    def test_every_question_has_all_fields(self):
        questions = Interview(INTERVIEW_JSON).questions
        self.assertEqual(27, len(questions))
        for q in questions:
            for key in ("id", "section", "question", "why", "example", "validation"):
                self.assertTrue(q.get(key), "missing %s on %s" % (key, q["id"]))


class TestFullInterview(Base):
    def test_writes_all_outputs(self):
        answers, transcript = self.full_interview()
        self.assertIsNotNone(answers)
        config = self.build_factory(answers)
        line = os.path.join(self.tmp, "lines", "weekly-digest")
        for path in ("factory.json", "FACTORY.md", "PLAN.md",
                     os.path.join(line, "brief.md"),
                     os.path.join(line, "acceptance.md"),
                     os.path.join(line, "checks.json")):
            self.assertTrue(os.path.exists(os.path.join(self.tmp, path)), path)
        state = read_json(os.path.join(self.tmp, "state.json"))
        self.assertEqual([100, 50, 20, 10], state["levels"])
        self.assertEqual(100, state["review_pct"])
        self.assertEqual(["fast model"], [config["models"]["worker_model"]][0:1])
        self.assertEqual(["mytool", "run", "--model", "fast", "--in", "-"],
                         config["lines"]["weekly-digest"]["worker_command"])

    def test_saves_after_every_answer(self):
        # Feed the first 13 answers' lines, then stop the stream.
        lines = flatten_answers(GOOD_ANSWERS)
        prefix = len(flatten_answers(GOOD_ANSWERS[:13]))
        iv = Interview(INTERVIEW_JSON, out=lambda s: None,
                       input_fn=feed_lines(lines[:prefix]))
        result = iv.run(self.tmp)
        self.assertIsNone(result)
        state = read_json(os.path.join(self.tmp, ".interview-state.json"))
        self.assertEqual(13, len(state["done"]))
        self.assertEqual("first_task", state["done"][1])


class TestValidation(unittest.TestCase):
    def test_vague_rule_is_rejected_with_fix_hint(self):
        ok, err = validate_rule("professional looking posts")
        self.assertFalse(ok)
        self.assertIn("vague", err.lower())
        self.assertIn("professional", err)

    def test_rule_without_any_checkable_part_is_rejected(self):
        ok, err = validate_rule("it should feel right")
        self.assertFalse(ok)
        self.assertIn("stranger", err.lower())

    def test_checkable_rule_passes(self):
        ok, err = validate_rule("Contains the exact phrase 'Digest:' at the start")
        self.assertTrue(ok, err)
        ok, _ = validate_rule("No sentence is longer than 25 words")
        self.assertTrue(ok)

    def test_number_bounds(self):
        ok, _, err = validate_answer({"type": "number", "min": 5, "max": 100, "integer": True}, "3")
        self.assertFalse(ok)
        self.assertIn("at least 5", err)
        ok, val, _ = validate_answer({"type": "number", "min": 5, "max": 100, "integer": True}, "5.0")
        self.assertTrue(ok)
        self.assertEqual(5, val)

    def test_command_parses_both_styles(self):
        ok, val, _ = validate_answer({"type": "command"}, 'mytool run --model "big model"')
        self.assertTrue(ok)
        self.assertEqual(["mytool", "run", "--model", "big model"], val)
        ok, val, _ = validate_answer({"type": "command"}, '["mytool", "run"]')
        self.assertTrue(ok)
        self.assertEqual(["mytool", "run"], val)
        ok, _, err = validate_answer({"type": "command"}, '')
        self.assertFalse(ok)

    def test_kpi_format(self):
        ok, val, err = validate_answer({"type": "kpis", "min_items": 1, "max_items": 3},
                                       "pieces | 2 | 4")
        self.assertTrue(ok, err)
        self.assertEqual({"name": "pieces", "today": 2.0, "target": 4.0}, val[0])
        ok, _, err = validate_answer({"type": "kpis", "min_items": 1, "max_items": 3},
                                     "pieces | two | 4")
        self.assertFalse(ok)
        self.assertIn("numbers", err.lower())

    def test_choice_allows_other(self):
        ok, val, _ = validate_answer({"type": "choice", "options": ["daily", "weekly"],
                                      "allow_other": True}, "every full moon")
        self.assertTrue(ok)
        self.assertEqual("every full moon", val)
        ok, _, _ = validate_answer({"type": "choice", "options": ["daily"], "allow_other": False},
                                   "sometimes")
        self.assertFalse(ok)


class TestTimeFit(unittest.TestCase):
    def test_warning_and_proposal_when_target_does_not_fit(self):
        answers = dict(ANSWER_MAP)
        answers.update({"minutes_per_day": 5, "minutes_per_review": 60,
                        "pieces_per_week": 10, "review_target_pct": 10})
        out = []
        iv = Interview(INTERVIEW_JSON, out=out.append, input_fn=feed_noop())
        iv.check_time_fit(answers)
        transcript = "\n".join(out)
        self.assertIn("TIME WARNING", transcript)
        # available 35 min/week; target needs 60 -> proposal at 5%
        proposal = fit_proposal(5, 60, 10, 10)
        self.assertEqual(5, proposal["review_pct"])
        self.assertIn("5% review", transcript)

    def test_no_warning_when_it_fits(self):
        out = []
        iv = Interview(INTERVIEW_JSON, out=out.append, input_fn=feed_noop())
        iv.check_time_fit(dict(ANSWER_MAP))
        self.assertFalse(any("TIME WARNING" in line for line in out))

    def test_fit_proposal_reduces_pieces_when_even_5_percent_is_too_much(self):
        proposal = fit_proposal(1, 120, 50, 5)
        self.assertEqual("pieces", proposal["fix"])
        self.assertEqual(5, proposal["review_pct"])
        self.assertLessEqual(proposal["pieces_per_week"] * 0.05 * 120, 7)


def feed_noop():
    def input_fn(_prompt=""):
        raise EOFError
    return input_fn


class TestRedCategoryAutodetect(Base):
    """Answers mentioning sending/publishing/payment/deleting/contracts add
    the red-line category automatically, and init tells the user."""
    def test_answers_mentioning_emails_add_send(self):
        config = self.build_factory()  # GOOD_ANSWERS: "Reply to supplier emails"
        self.assertIn("send", config["lines"]["weekly-digest"]["categories"])

    def test_clean_answers_add_no_category(self):
        answers = dict(ANSWER_MAP)
        answers["weekly_manual"] = "Write product descriptions\nSummarize the week"
        config = build_config(answers)
        self.assertEqual([], config["lines"]["weekly-digest"]["categories"])

    def test_each_red_topic_maps_to_its_category(self):
        base = dict(ANSWER_MAP)
        for word, cat in (("payment", "money"), ("publishing", "publish"),
                          ("deleting", "delete"), ("contracts", "contract")):
            answers = dict(base)
            answers["needs_you"] = "anything about %s" % word
            config = build_config(answers)
            self.assertIn(cat, config["lines"]["weekly-digest"]["categories"],
                          "%s must add %s" % (word, cat))

    def test_init_tells_the_user_about_the_added_category(self):
        import contextlib
        import io
        import factory
        answers = dict(ANSWER_MAP)
        config = build_config(answers)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            factory.finish_init(self.tmp, answers)
        out = buf.getvalue()
        self.assertIn("RED LINE", out)
        self.assertIn("send", out)

    def test_factory_md_says_the_line_only_writes_to_out(self):
        self.build_factory()
        with open(os.path.join(self.tmp, "FACTORY.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("only writes", text)
        self.assertIn(os.path.join("lines", "weekly-digest", "out"), text)
