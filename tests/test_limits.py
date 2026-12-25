"""The limits of the catalog are data under a hard ceiling in code (scripts/catalog_limits.py)."""
import sys
import tomllib
import unittest

from support import *  # noqa: F401,F403
from support import ROOT, S, gen

L = sys.modules["catalog_limits"]


class Limits(unittest.TestCase):
    def test_the_shipped_file_gives_the_values_of_the_code_before(self):
        self.assertEqual(S.ICON_LIMIT, 1024 * 1024)
        self.assertEqual(S.SCREENSHOT_LIMIT, 5 * 1024 * 1024)
        self.assertEqual(gen.VALID_DAYS, 35)

    def test_a_lower_value_is_taken(self):
        limits, problems = L.effective_limits({"limits": {"icon_bytes": 10, "screenshot_bytes": 20, "valid_days": 9}})
        self.assertEqual(problems, [])
        self.assertEqual(limits, {"icon_bytes": 10, "screenshot_bytes": 20, "valid_days": 9})

    def test_a_value_above_the_ceiling_is_cut_and_reported(self):
        limits, problems = L.effective_limits({"limits": {"icon_bytes": 10, "screenshot_bytes": 20, "valid_days": 36}})
        self.assertEqual(limits["valid_days"], 35)
        self.assertEqual(len(problems), 1)
        self.assertIn("valid_days", problems[0])

    def test_a_validity_under_the_floor_is_raised_and_reported(self):
        for days in (7, 1):
            limits, problems = L.effective_limits({"limits": {"icon_bytes": 10, "screenshot_bytes": 20, "valid_days": days}})
            self.assertEqual(limits["valid_days"], 8, days)
            self.assertEqual(len(problems), 1, days)
            self.assertIn("floor", problems[0])
        limits, problems = L.effective_limits({"limits": {"icon_bytes": 10, "screenshot_bytes": 20, "valid_days": 8}})
        self.assertEqual((limits["valid_days"], problems), (8, []))

    def test_a_removed_zero_negative_or_odd_limit_is_refused(self):
        for bad in (0, -1, True, 1.5, "7"):
            limits, problems = L.effective_limits({"limits": {"icon_bytes": 10, "screenshot_bytes": 20, "valid_days": bad}})
            self.assertEqual(limits["valid_days"], 35, bad)
            self.assertEqual(len(problems), 1, bad)
        limits, problems = L.effective_limits({"limits": {"icon_bytes": 10, "screenshot_bytes": 20}})
        self.assertEqual(len(problems), 1)

    def test_a_missing_table_and_an_unknown_name_are_problems(self):
        self.assertTrue(L.effective_limits({})[1])
        self.assertTrue(L.effective_limits(None)[1])
        _, problems = L.effective_limits({"limits": {"icon_bytes": 1, "screenshot_bytes": 1, "valid_days": 8, "extra": 1}})
        self.assertEqual(len(problems), 1)

    def test_load_stops_the_run_on_a_problem(self):
        with self.assertRaises(SystemExit):
            L.load(str(ROOT / "data" / "no-such-file.toml"))

    def test_the_shipped_file_has_no_problem(self):
        with open(ROOT / "data" / "catalog-policy.toml", "rb") as handle:
            self.assertEqual(L.effective_limits(tomllib.load(handle))[1], [])


if __name__ == "__main__":
    unittest.main()
