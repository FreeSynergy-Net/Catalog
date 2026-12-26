"""Tests of the format directory (docs/format.md): the emission, the byte-identical old output, the gates 1-7 with a red example each,
and the serial rule. Fixtures only: no network, and the signed catalog.xml is never written."""
import copy
import pathlib
import re
import tempfile
import tomllib
import unittest
import xml.etree.ElementTree as ET

from support import ROOT, gen, load, with_

policy = load("format_policy")
directory = load("format_directory")
BOUNDS, _ = policy.effective_bounds(tomllib.loads((ROOT / "data" / "catalog-policy.toml").read_text()))
EXAMPLE = tomllib.loads((ROOT / "examples" / "format-directory.example.toml").read_text())


def fmt(key, mediatype, **kw):
    """A format offer fixture (kind = format)."""
    p = with_(id=key, kind="format", mediatypes=[mediatype], families=["picture"], claims=["read"], reads=True, writes=False, open="open")
    p.update(kw)
    return p


OFFERS = [fmt("fs-format-png", "image/png"), fmt("fs-format-jpeg", "image/jpeg", families=["raster"])]


def refusals(data, offers=OFFERS, bounds=BOUNDS):
    return " | ".join(str(i) for i in directory.check(data, offers, bounds) if i.error)


def changed(**kw):
    data = copy.deepcopy(EXAMPLE)
    data.update(kw)
    return data


class Emission(unittest.TestCase):
    def test_old_output_is_byte_identical_without_a_directory(self):
        text = (ROOT / "catalog.xml").read_text(encoding="utf-8")
        m = re.fullmatch(r'<\?xml version="1.0" encoding="UTF-8"\?>\n<components version="1.0" origin="freesynergy" fs-serial="(\d+)" fs-expires="(\d+)">\n(.*)\n</components>\n', text, re.S)
        self.assertIsNotNone(m, "the published catalog has the schema-1 root")
        self.assertEqual(gen.catalog_text(m[3], m[1], m[2], 1), text)
        self.assertEqual(gen.catalog_text(m[3], m[1], m[2], 1, directory.directory_xml(None)), text)

    def test_the_real_data_file_has_no_family(self):
        self.assertIsNone(gen.format_directory([], ROOT))
        self.assertEqual(directory.directory_xml(tomllib.loads((ROOT / "data" / "format-directory.toml").read_text())), "")

    def test_example_is_valid_and_emitted_as_one_element(self):
        self.assertEqual(refusals(EXAMPLE), "")
        text = gen.catalog_text("  <component><id>x</id></component>", "5", "9", 1, directory.directory_xml(EXAMPLE), "4")
        root = ET.fromstring(text)
        self.assertEqual((root.get("fs-schema"), root.get("fs-serial")), ("2", "5"))
        found = root.findall("fs-directory")
        self.assertEqual(len(found), 1)
        self.assertEqual([f.get("key") for f in found[0].findall("family")], ["picture", "raster"])
        self.assertEqual(found[0].find("family[@key='raster']").get("parents"), "picture")
        langs = {t.get("{http://www.w3.org/XML/1998/namespace}lang"): t.text for t in found[0].find("family[@key='picture']").findall("title")}
        self.assertEqual(langs, {"en": "Picture", "de": "Bild"})
        self.assertEqual(found[0].find("order").get("nodes"), "fs-format-png fs-format-jpeg")
        self.assertEqual([(a.get("mediatype"), a.get("node")) for a in found[0].findall("assign")], [("image/png", "fs-format-png"), ("image/jpeg", "fs-format-jpeg")])
        self.assertEqual(directory.root_issues(text), [])

    def test_format_offer_copies_its_declaration(self):
        values = dict(re.findall(r'<value key="([^"]+)">([^<]*)</value>', gen.schema.custom_values(fmt("fs-format-png", "image/png", endings=["png"]), "format", "tar.gz", "https://x/s.asc")))
        self.assertEqual((values["fs:kind"], values["fs:families"], values["fs:claims"], values["fs:writes"], values["fs:open"], values["fs:endings"]), ("format", "picture", "read", "false", "open", "png"))


class Gates(unittest.TestCase):
    def test_gate1_unknown_parent(self):
        data = changed(family=[{"key": "raster", "parents": ["nope"], "title": {"en": "R", "de": "R"}}])
        self.assertIn("unknown parent `nope`", refusals(data, []))

    def test_gate1_cycle_and_parents_first(self):
        cycle = changed(family=[{"key": "a", "parents": ["b"], "title": {"en": "A", "de": "A"}}, {"key": "b", "parents": ["a"], "title": {"en": "B", "de": "B"}}])
        self.assertIn("cycle", refusals(cycle, []))
        self.assertIn("cycle", refusals(changed(family=[{"key": "a", "parents": ["a"], "title": {"en": "A", "de": "A"}}]), []))
        late = changed(family=[{"key": "a", "parents": ["b"], "title": {"en": "A", "de": "A"}}, {"key": "b", "parents": [], "title": {"en": "B", "de": "B"}}])
        self.assertIn("must be listed before it", refusals(late, []))

    def test_gate1_title_needs_both_languages(self):
        self.assertIn("title", refusals(changed(family=[{"key": "a", "parents": [], "title": {"en": "A"}}]), []))
        self.assertIn("title", refusals(changed(family=[{"key": "a", "parents": [], "title": "A"}]), []))

    def test_gate2_a_format_never_creates_a_family(self):
        self.assertIn("is not a family of the directory", refusals(EXAMPLE, [fmt("fs-format-png", "image/png", families=["brand-new"])]))
        self.assertIn("is not a family of the directory", refusals(None, [fmt("fs-format-png", "image/png")]))  # no table at all

    def test_gate3_wildcards_and_media_type_bound(self):
        for wild in ("*/*", "*", "image/*"):
            self.assertIn("wildcard", refusals(EXAMPLE, [fmt("fs-format-png", wild)]), wild)
            self.assertIn("wildcard", refusals(changed(assign=[{"mediatype": wild, "node": "fs-format-png"}]), OFFERS), wild)
        many = fmt("fs-format-png", "image/png", mediatypes=[f"image/x{n}" for n in range(BOUNDS["max_media_types"] + 1)])
        self.assertIn("the bound is", refusals(EXAMPLE, [many]))

    def test_gate4_assignments_and_order(self):
        twice = changed(assign=EXAMPLE["assign"] + [{"mediatype": "image/png", "node": "fs-format-jpeg"}])
        self.assertIn("`image/png` is assigned twice", refusals(twice))
        self.assertIn("does not offer that media type", refusals(changed(assign=[{"mediatype": "image/gif", "node": "fs-format-png"}])))
        self.assertIn("is listed more than once", refusals(changed(order=["fs-format-png", "fs-format-png"])))
        self.assertIn("is not a format offer", refusals(changed(order=["fs-format-png", "ghost"])))
        self.assertIn("is not a format offer", refusals(changed(assign=[{"mediatype": "image/png", "node": "ghost"}])))

    def test_gate5_closed_with_writes(self):
        self.assertIn("must not be written", refusals(EXAMPLE, [fmt("fs-format-png", "image/png", open="closed", writes=True)]))
        self.assertEqual(refusals(EXAMPLE, [fmt("fs-format-png", "image/png", open="closed", writes=False), OFFERS[1]]), "")

    def test_gate6_key_syntax(self):
        for bad in ("Picture", "pic ture", "-a", "a--b", "a_b", "x" * (BOUNDS["max_key_length"] + 1), ""):
            self.assertIn("is not a key" if len(bad) <= BOUNDS["max_key_length"] else "longer", refusals(changed(family=[{"key": bad, "parents": [], "title": {"en": "A", "de": "A"}}]), []), bad)
        self.assertIn("format key", refusals(EXAMPLE, [fmt("Fs_Format", "image/png")]))

    def test_gate7_policy_is_a_ceiling_with_a_floor_in_code(self):
        _, problems = policy.effective_bounds({"format-directory": dict(policy.HARD_CEILING)})
        self.assertEqual(problems, [])
        for name in policy.HARD_CEILING:
            for value in (0, -1, True, "3", None):
                table = dict(policy.HARD_CEILING, **{name: value})
                _, problems = policy.effective_bounds({"format-directory": table})
                self.assertTrue(any(name in p for p in problems), (name, value))
            table = {k: v for k, v in policy.HARD_CEILING.items() if k != name}  # absent
            self.assertTrue(any(name in p for p in policy.effective_bounds({"format-directory": table})[1]), name)
            high = dict(policy.HARD_CEILING, **{name: 10 ** 9})
            bounds, problems = policy.effective_bounds({"format-directory": high})
            self.assertEqual(bounds[name], policy.HARD_CEILING[name])  # cut to the ceiling, never taken
            self.assertTrue(problems)
        self.assertTrue(policy.effective_bounds({})[1])
        self.assertTrue(policy.effective_bounds(None)[1])

    def test_gate7_bounds_hold_in_the_directory(self):
        small = dict(BOUNDS, max_families=1, max_order=1, max_depth=1, max_parents=1)
        self.assertIn("the bound is 1", refusals(EXAMPLE, bounds=small))
        self.assertIn("levels deep", refusals(EXAMPLE, bounds=dict(BOUNDS, max_depth=1)))

    def test_gate7_runs_on_the_data_files(self):
        with tempfile.TemporaryDirectory() as work:
            (pathlib.Path(work) / "data").mkdir()
            (pathlib.Path(work) / "data" / "format-directory.toml").write_text((ROOT / "examples" / "format-directory.example.toml").read_text())
            with self.assertRaises(SystemExit) as why:  # families but no policy file: the bound is data, never a default
                gen.format_directory(OFFERS, work)
            self.assertIn("table [format-directory] is missing", str(why.exception))
            (pathlib.Path(work) / "data" / "catalog-policy.toml").write_text((ROOT / "data" / "catalog-policy.toml").read_text().replace("max_families = 64", "max_families = 0"))
            with self.assertRaises(SystemExit) as why:
                gen.format_directory(OFFERS, work)
            self.assertIn("max_families must be a whole number of at least 1", str(why.exception))
            (pathlib.Path(work) / "data" / "catalog-policy.toml").write_text((ROOT / "data" / "catalog-policy.toml").read_text())
            self.assertEqual([f["key"] for f in gen.format_directory(OFFERS, work)["family"]], ["picture", "raster"])

    def test_format_offer_without_a_directory_is_refused_by_check(self):
        with tempfile.TemporaryDirectory() as work:
            with self.assertRaises(SystemExit) as why:
                gen.format_directory([fmt("fs-format-png", "image/png")], work)
            self.assertIn("is not a family of the directory", str(why.exception))


class SerialRule(unittest.TestCase):
    def test_schema_2_catalog_without_serial_is_refused(self):
        marked = '<components version="1.0" origin="freesynergy" fs-schema="2" fs-expires="9"></components>'
        self.assertIn("needs a serial", " ".join(map(str, directory.root_issues(marked))))
        with_directory = '<components version="1.0" fs-schema="2"><fs-directory/></components>'
        self.assertIn("needs a serial", " ".join(map(str, directory.root_issues(with_directory))))
        for bad in ("0", "", "abc", "-5", "01"):
            self.assertTrue(directory.root_issues(f'<components fs-schema="2" fs-serial="{bad}"></components>'), bad)
        self.assertEqual(directory.root_issues('<components fs-schema="2" fs-serial="1798065004" fs-issued="1798065004" fs-expires="1800657004"></components>'), [])
        self.assertEqual(directory.root_issues('<components origin="freesynergy"></components>'), [])  # schema 1: not needed

    def test_schema_2_needs_issued_and_expires_after_it(self):
        ok = '<components fs-schema="2" fs-serial="5" fs-issued="{}" fs-expires="{}"></components>'
        self.assertEqual(directory.root_issues(ok.format("10", "11")), [])
        for issued, expires in (("10", "10"), ("10", "9"), ("", "11"), ("1e1", "11"), ("-1", "11"), ("10", "x"), ("10", "")):
            self.assertTrue(directory.root_issues(ok.format(issued, expires)), (issued, expires))
        self.assertIn("needs `fs-issued`", " ".join(map(str, directory.root_issues('<components fs-schema="2" fs-serial="5" fs-expires="11"></components>'))))
        self.assertIn("needs `fs-issued`", " ".join(map(str, directory.root_issues('<components fs-schema="2" fs-serial="0" fs-expires="0"></components>'))))  # the old example shape
        self.assertEqual(directory.root_issues('<components fs-serial="5" fs-expires="0"></components>'), [])  # schema 1: both optional
        self.assertTrue(directory.root_issues('<components fs-serial="5" fs-issued="x"></components>'))  # but digits when present

    def test_generator_writes_issued_for_schema_2_only(self):
        text = gen.catalog_text("", "7", "99", 2, "", 7)
        self.assertIn(' fs-serial="7" fs-issued="7" fs-expires="99">', text)
        self.assertEqual(directory.root_issues(text), [])
        self.assertNotIn("fs-issued", gen.catalog_text("", "7", "99", 1, "", 7))
        with self.assertRaises(ValueError):
            gen.catalog_text("", "7", "99", 2)

    def test_directory_without_schema_marker_or_twice_is_refused(self):
        self.assertTrue(directory.root_issues('<components fs-serial="5"><fs-directory/></components>'))
        self.assertTrue(directory.root_issues('<components fs-schema="2" fs-serial="5"><fs-directory/><fs-directory/></components>'))

    def test_generator_refuses_to_write_a_schema_2_catalog_without_serial(self):
        text = gen.catalog_text("", "", "9", 2, "", 8)
        self.assertTrue(directory.root_issues(text))


if __name__ == "__main__":
    unittest.main()
