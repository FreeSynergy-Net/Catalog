"""The kinds of a package are data under a closed list of component types in code (scripts/catalog_kinds.py)."""
import sys
import unittest

from support import *  # noqa: F401,F403
from support import ROOT, S

K = sys.modules["catalog_kinds"]


class Kinds(unittest.TestCase):
    def test_the_shipped_file_gives_the_table_of_the_code_before(self):
        self.assertEqual(
            S.KINDS,
            {"program": "desktop-application", "frontend": "desktop-application", "component": "addon", "theme": "addon",
             "server": "service", "icon-theme": "icon-theme", "format": "addon"},
        )
        self.assertEqual(list(S.KINDS), ["program", "frontend", "component", "theme", "server", "icon-theme", "format"])
        self.assertEqual(S.NEW_KINDS, ("server", "icon-theme", "format"))

    def test_the_shipped_file_has_no_problem(self):
        import tomllib
        with open(ROOT / "data" / "kinds.toml", "rb") as handle:
            self.assertEqual(K.parse(tomllib.load(handle))[2], [])

    def test_a_missing_or_empty_table_is_a_problem(self):
        for data in ({}, {"kind": []}, {"kind": "program"}, None):
            self.assertTrue(K.parse(data)[2], data)

    def test_a_doubled_name_a_bad_name_and_an_unknown_component_type_are_refused(self):
        rows = [
            {"name": "a", "component": "addon"},
            {"name": "a", "component": "addon"},          # doubled
            {"name": "Bad", "component": "addon"},        # form
            {"name": "b", "component": "web-application"},  # not in the closed list
            {"name": "c", "component": "addon", "new": "yes"},  # not a flag
            {"name": "d", "component": "addon", "extra": 1},    # unknown key (kind kept, key reported)
        ]
        kinds, new, problems = K.parse({"kind": rows})
        self.assertEqual(list(kinds), ["a", "d"])
        self.assertEqual(new, ())
        self.assertEqual(len(problems), 5)

    def test_new_marks_the_kinds_old_stores_drop(self):
        kinds, new, problems = K.parse({"kind": [{"name": "x", "component": "service", "new": True}, {"name": "y", "component": "addon"}]})
        self.assertEqual((list(kinds), new, problems), (["x", "y"], ("x",), []))

    def test_a_missing_file_stops_the_run(self):
        with self.assertRaises(SystemExit):
            K.load(str(ROOT / "data" / "no-such-kinds.toml"))


if __name__ == "__main__":
    unittest.main()
