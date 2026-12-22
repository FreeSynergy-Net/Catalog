import os
import pathlib
import tempfile
import unittest

import support

shape = support.load("check_generated_shape")
GOOD_XML = "<components><component><id>fs-a</id></component></components>"


class ShapeTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self._tmp.name)
        (self.root / "catalog.xml").write_text(GOOD_XML)
        (self.root / "catalog.xml.sha256").write_text("x  catalog.xml\n")
        (self.root / "catalog.drafts").write_text("")

    def tearDown(self):
        self._tmp.cleanup()

    def problems(self):
        return shape.check(str(self.root))

    def test_good_shape(self):
        self.assertEqual(self.problems(), [])

    def test_drafts_directory_of_regular_files_is_fine(self):
        (self.root / "catalog.drafts").unlink()
        (self.root / "catalog.drafts").mkdir()
        (self.root / "catalog.drafts" / "a").write_text("fs-a v1")
        self.assertEqual(self.problems(), [])

    def test_broken_xml(self):
        (self.root / "catalog.xml").write_text("<components><oops></components>")
        self.assertIn("does not parse", " ".join(self.problems()))

    def test_entity_declaration_refused(self):
        (self.root / "catalog.xml").write_text('<!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>')
        self.assertIn("DOCTYPE", " ".join(self.problems()))

    def test_extra_entry(self):
        (self.root / "evil.sh").write_text("x")
        self.assertIn("unexpected entry evil.sh", self.problems())

    def test_missing_xml(self):
        (self.root / "catalog.xml").unlink()
        self.assertIn("catalog.xml is missing", self.problems())

    def test_symlink_xml(self):
        (self.root / "catalog.xml").unlink()
        os.symlink("/etc/passwd", self.root / "catalog.xml")
        self.assertIn("catalog.xml is a symlink, not a regular file", self.problems())

    def test_symlink_inside_drafts(self):
        (self.root / "catalog.drafts").unlink()
        (self.root / "catalog.drafts").mkdir()
        os.symlink("/etc/passwd", self.root / "catalog.drafts" / "a")
        self.assertIn("catalog.drafts/a is a symlink, not a regular file", self.problems())

    def test_drafts_symlink(self):
        (self.root / "catalog.drafts").unlink()
        os.symlink("/etc", self.root / "catalog.drafts")
        self.assertIn("catalog.drafts is a symlink, not a regular file", self.problems())


if __name__ == "__main__":
    unittest.main()
