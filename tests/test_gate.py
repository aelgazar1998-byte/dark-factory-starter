from factorylib.gate import normalize_number, numbers_in, run_gate
from tests.common import Base


def fake_run(codes):
    """run_cmd stub: pops the next exit code for custom checks."""
    codes = iter(codes)

    def run_cmd(cmd, stdin_text, timeout):
        return (next(codes), "", "custom check said no")
    return run_cmd


PASS = fake_run([])


class TestGate(Base):
    def test_required_missing_and_present(self):
        checks = {"required": ["Digest:"]}
        ok, errors = run_gate(checks, "Digest: things", "src", PASS)
        self.assertTrue(ok)
        ok, errors = run_gate(checks, "No header here", "src", PASS)
        self.assertFalse(ok)
        self.assertIn("missing required text: 'Digest:'", errors[0])

    def test_forbidden_text_case_insensitive(self):
        checks = {"forbidden": ["guaranteed"]}
        ok, errors = run_gate(checks, "We sold GUARANTEED results", "src", PASS)
        self.assertFalse(ok)
        self.assertIn("forbidden text present", errors[0])

    def test_length_bounds(self):
        checks = {"length": {"min": 10, "max": 20}}
        ok, _ = run_gate(checks, "too short", "src", PASS)
        self.assertFalse(ok)
        ok, _ = run_gate(checks, "x" * 21, "src", PASS)
        self.assertFalse(ok)
        ok, _ = run_gate(checks, "x" * 15, "src", PASS)
        self.assertTrue(ok)

    def test_numbers_from_source_all_must_appear(self):
        checks = {"numbers": {"from_source": True}}
        ok, errors = run_gate(checks, "June saw 250 units", "June report: 250 units, 1250 revenue",
                              PASS)
        self.assertFalse(ok)
        self.assertTrue(any("1250" in e for e in errors))
        ok, _ = run_gate(checks, "250 and 1250 both here", "June report: 250 units, 1250 revenue",
                         PASS)
        self.assertTrue(ok)

    def test_numbers_min_count(self):
        checks = {"numbers": {"from_source": True, "min_count": 1}}
        ok, _ = run_gate(checks, "only 250 mentioned", "June: 250 units, 1250 revenue", PASS)
        self.assertTrue(ok)

    def test_custom_check_exit_codes(self):
        checks = {"custom": {"command": ["python3", "check.py"], "timeout": 10}}
        ok, errors = run_gate(checks, "piece", "src", fake_run([1]))
        self.assertFalse(ok)
        self.assertIn("custom check failed", errors[0])
        ok, _ = run_gate(checks, "piece", "src", fake_run([0]))
        self.assertTrue(ok)

    def test_number_normalization_handles_comma_decimal(self):
        self.assertEqual("12.5", normalize_number("12,5"))
        self.assertEqual("1250", normalize_number("1250"))
        self.assertEqual(["250", "1250"], numbers_in("250 units, revenue 1250"))


class TestOnlyFromSource(Base):
    SOURCE = "margin 12.5, change -67.4, revenue 1,250 from 250 units"

    def gate(self, piece, extra=None):
        checks = {"numbers": {"only_from_source": True}}
        checks["numbers"].update(extra or {})
        return run_gate(checks, piece, self.SOURCE, PASS)

    def test_every_piece_number_must_exist_in_source(self):
        ok, errors = self.gate("margin 12.5 and 999 complaints")
        self.assertFalse(ok)
        self.assertTrue(any("999" in e for e in errors), errors)
        self.assertTrue(any("line 1" in e for e in errors), errors)

    def test_error_names_the_number_and_the_line(self):
        ok, errors = self.gate("first line fine\nsecond too\nbut 7 is invented here")
        self.assertFalse(ok)
        self.assertIn("line 3: number 7 is not in the source", errors[0])

    def test_whole_numbers_25_does_not_match_1250(self):
        ok, errors = self.gate("we sold 25 units")
        self.assertFalse(ok, "25 must not be satisfied by the source's 1250")
        ok, _ = self.gate("we sold 1250 units and 250 returned")
        self.assertTrue(ok)

    def test_thousands_decimal_percent_and_decline_wording(self):
        ok, errors = self.gate("Revenue 1,250 from 250 units; margin 12.5%; "
                               "a decline of 67.4%.")
        self.assertTrue(ok, errors)
        ok, errors = self.gate("margin 12,5 percent, revenue 1250, decline of 67.4 percent")
        self.assertTrue(ok, errors)

    def test_allowed_list_for_dates_and_counts(self):
        ok, errors = self.gate("In 2026 we shipped 4 batches, revenue 1250.")
        self.assertFalse(ok, "4 and 2026 are not in the source")
        ok, errors = self.gate("In 2026 we shipped 4 batches, revenue 1250.",
                               extra={"allowed": ["4", "2026"]})
        self.assertTrue(ok, errors)

    def test_from_source_is_whole_number_too(self):
        checks = {"numbers": {"from_source": True}}
        ok, errors = run_gate(checks, "we moved 1250 units", "sold 25 items, 1250 total", PASS)
        self.assertFalse(ok, "25 must not count as present via the 1250 substring")
        self.assertTrue(any("25" in e for e in errors))
