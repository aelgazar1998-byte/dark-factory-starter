import os
from unittest import mock

from factorylib.interview import Interview
from tests.common import (Base, GOOD_ANSWERS, INTERVIEW_JSON, QUESTION_IDS,
                          feed_lines, flatten_answers, read_json)

ALL_LINES = flatten_answers(GOOD_ANSWERS)
PREFIX_13 = len(flatten_answers(GOOD_ANSWERS[:13]))


class TestResume(Base):
    def test_stop_and_resume_finishes_the_interview(self):
        # Session 1: answer 13 questions, then the stream ends.
        out1 = []
        iv1 = Interview(INTERVIEW_JSON, out=out1.append,
                        input_fn=feed_lines(ALL_LINES[:PREFIX_13]))
        result1 = iv1.run(self.tmp)
        self.assertIsNone(result1)
        self.assertIn("Stopped after 13 of 27", "\n".join(out1))

        state = read_json(os.path.join(self.tmp, ".interview-state.json"))
        self.assertEqual(13, len(state["done"]))
        self.assertEqual(QUESTION_IDS[12], state["done"][-1])

        # Session 2: resume; only the remaining 13 get asked.
        out2 = []
        suffix = ALL_LINES[PREFIX_13:]
        asked = {"n": 0}

        def resume_input(_prompt=""):
            asked["n"] += 1
            return suffix[asked["n"] - 1]

        iv2 = Interview(INTERVIEW_JSON, out=out2.append, input_fn=resume_input)
        result2 = iv2.run(self.tmp)
        self.assertIsNotNone(result2)
        transcript2 = "\n".join(out2)
        self.assertIn("Resuming: 13 of 27 answered", transcript2)
        self.assertEqual(len(suffix), asked["n"], "only the unanswered questions get asked")
        self.assertEqual(float(GOOD_ANSWERS[13]), result2[QUESTION_IDS[13]])

    def test_enter_means_the_capital_letter(self):
        iv = Interview(INTERVIEW_JSON, out=lambda s: None, input_fn=lambda _p="": "")
        with mock.patch("sys.stdin") as stdin:
            stdin.isatty.return_value = True
            self.assertTrue(iv.confirm("Save this factory? [Y/n]"))
            self.assertFalse(iv.confirm("Apply these numbers instead? [y/N]"))

    def test_resume_state_removed_after_success(self):
        _, _ = self.full_interview()
        self.assertFalse(os.path.exists(os.path.join(self.tmp, ".interview-state.json")))
