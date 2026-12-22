"""Tests for the sheet-only grant (CUT-installer-catalog section 10, D3): the entry words, the floors, the reserved names, duplicate claims."""
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

from support import GOOD, ROOT, S, build, gen, release_for, with_

SHEET = {"asset": "fs-sheet-x-{version}-1.noarch.rpm", "format": "rpm", "kind": "component", "module": "notes", "served-by": "fs-object-host", "module-kind": "sheet"}
RESERVED = {"vault": "fs-module-vault", "person": "fs-module-person"}


def refused(p):
    return [str(i) for i in S.validate(p, None, 2) if i.refused]


def claims(packages, reserved=RESERVED):
    return [i for i in S.check_catalog(packages, None, reserved, check_names=True) if i.refused]


class SheetGrant(unittest.TestCase):
    def test_sheet_grant_is_parsed_and_green(self):
        p = with_(**SHEET)
        self.assertEqual(refused(p), [])
        self.assertEqual(claims([p]), [])
        self.assertEqual(S.module_names(p), ["notes"])
        self.assertEqual(S.module_names(with_(**{**SHEET, "module": ["a", "b"]})), ["a", "b"])
        self.assertEqual([i for i in S.validate(p, None, 2) if i.error], [])

    def test_grant_reaches_the_signed_entry(self):
        values = {v.get("key"): v.text for v in ET.fromstring(build(with_(**SHEET))).iter("value")}
        self.assertEqual((values["fs:module-kind"], values["fs:served-by"], values["fs:module"]), ("sheet", "fs-object-host", "notes"))

    def test_non_sheet_package_is_unchanged(self):
        self.assertEqual(refused(GOOD), [])
        self.assertEqual(claims([GOOD]), [])
        self.assertNotIn("fs:module", build(GOOD))

    def test_owner_may_take_its_name_a_stranger_may_not(self):
        self.assertEqual(claims([with_(**{**SHEET, "id": "fs-module-person", "module": "person"})]), [])
        stranger = claims([with_(**{**SHEET, "module": "person"})])
        self.assertIn("owned by `fs-module-person`", str(stranger[0]))

    def test_old_grant_that_collides_with_the_owned_list_is_not_kept(self):
        old = '<component><id>fs-x</id><value key="fs:module">notes,vault</value></component>'
        gen.CTX["reserved"] = RESERVED
        self.assertFalse(gen.still_allowed(old, "fs-x"))
        self.assertTrue(gen.still_allowed(old.replace(",vault", ""), "fs-x"))
        self.assertTrue(gen.still_allowed("<component><id>fs-x</id></component>", "fs-x"))  # an entry without a grant is untouched
        gen.CTX["reserved"] = None
        self.assertFalse(gen.still_allowed(old, "fs-x"))  # unreadable list: nothing is kept
        gen.CTX["reserved"] = {}

    def test_reserved_name_is_refused(self):
        self.assertIn("owned by", " ".join(str(i) for i in claims([with_(**{**SHEET, "module": "vault"})])))
        self.assertEqual(len(claims([with_(**{**SHEET, "module": ["notes", "person"]})])), 1)  # only the reserved one counts

    def test_unreadable_reserved_list_refuses_every_sheet(self):
        self.assertEqual(len(claims([with_(**SHEET)], reserved=None)), 1)

    def test_duplicate_claim_is_refused_for_both(self):
        a, b = with_(**SHEET), with_(**{**SHEET, "id": "fs-y", "repo": "FreeSynergy-Net/fs-y"})
        found = claims([a, b])
        self.assertEqual(sorted(i.package for i in found), ["fs-x", "fs-y"])  # neither wins
        self.assertIn("also claimed by fs-y", str(found[0]))
        self.assertEqual(claims([a, with_(**{**SHEET, "id": "fs-y", "module": "other"})]), [])  # counter-test: different names

    def test_sheet_with_a_binary_main_file_is_refused(self):
        for asset in ("fs-x-{version}-1.x86_64.rpm", "fs-x-{version}-linux-x86_64.tar.gz", "fs-x-{version}.exe"):
            self.assertIn("carries no code", " ".join(refused(with_(**{**SHEET, "asset": asset}))), asset)

    def test_sheet_with_a_binary_in_the_release_is_refused(self):
        p = with_(**SHEET)
        rel = release_for(p)
        rel["assets"].append({"name": "fs-x-0.0.2-1.x86_64.rpm", "browser_download_url": "https://x/a", "size": 1})
        gen.CTX.update(schema=2, caps=None, refused=set(), checked=True)
        with mock.patch.object(gen, "gh", lambda _path: rel):
            with self.assertRaises(gen.Refused):
                gen.entry(p)
        gen.CTX["checked"] = False
        self.assertEqual(S.code_assets(["a.noarch.rpm", "a.noarch.rpm.asc", "SHA256SUMS.txt"]), [])  # counter-test: data files only

    def test_served_by_other_than_the_object_host_is_refused(self):
        self.assertIn("fs-object-host", " ".join(refused(with_(**{**SHEET, "served-by": "fs-starter"}))))
        self.assertIn("served-by", " ".join(refused(with_(**{k: v for k, v in SHEET.items() if k != "served-by"}))))

    def test_grant_without_the_sort_word_is_refused(self):
        self.assertIn("module-kind", " ".join(refused(with_(module="notes", **{"served-by": "fs-object-host"}))))

    def test_bad_names_are_refused(self):
        for bad in ("Notes", "", 7, [], ["a", "a"], ["a", 3]):
            self.assertTrue(refused(with_(**{**SHEET, "module": bad})), bad)

    def test_refused_entry_is_skipped_and_the_old_one_kept(self):
        p = with_(**{**SHEET, "module": "vault"})
        gen.CTX.update(schema=2, caps=None, refused={"fs-x"}, checked=True)
        with self.assertRaises(gen.Refused):
            gen.entry(p)
        gen.CTX["checked"] = False

    def test_the_real_reserved_list_parses_and_names_the_floor(self):
        names = S.parse_reserved((ROOT / "data" / "reserved-modules.toml").read_text())
        self.assertTrue({"vault", "account", "person", "guard", "message", "connection", "access", "build", "donation"} <= set(names))
        with self.assertRaises(ValueError):
            S.parse_reserved("[owners]")
        with self.assertRaises(ValueError):
            S.parse_reserved("not toml [")

    def test_native_classes_and_owners_agree(self):
        import tomllib
        data = tomllib.loads((ROOT / "data" / "reserved-modules.toml").read_text())
        owners, classes = data["owners"], data["classes"]
        native, sheet_native = set(classes["native"]), set(classes["sheet-native"])
        self.assertTrue({"vault", "guard", "message", "connection", "access", "build", "group", "packages", "catalog", "capture"} <= native)
        self.assertEqual(native & sheet_native, set())
        for n in native | sheet_native:  # every listed module has an owner line, and that owner is its own package
            self.assertEqual(owners.get(n) and owners[n].startswith("fs-module-"), True, n)
        host_side = {"starter", "object-host", "account"}  # not modules of the sort: the programs that serve sheets, and the account alias
        self.assertEqual(sorted(set(owners) - native - sheet_native - host_side), [])  # every other owner line is classified

    def test_every_sheet_and_natives_module_is_owned_by_its_own_package(self):
        names = S.parse_reserved((ROOT / "data" / "reserved-modules.toml").read_text())
        import tomllib
        classes = tomllib.loads((ROOT / "data" / "reserved-modules.toml").read_text())["classes"]
        for n in "recipe survey table planning event document drawing files workflow person".split():
            self.assertEqual(names[n], f"fs-module-{n}")
            self.assertIn(n, classes["sheet-native"])

    def test_every_binary_module_of_packages_toml_is_reserved(self):
        import tomllib
        names = S.parse_reserved((ROOT / "data" / "reserved-modules.toml").read_text())
        packages = tomllib.loads((ROOT / "packages.toml").read_text())["package"]
        own = [p["id"].removeprefix("fs-module-") for p in packages if p["id"].startswith("fs-module-") and p["asset"].endswith(".x86_64.rpm")]
        self.assertEqual([n for n in own if n not in names], [])
        self.assertEqual([n for n in own if names[n] != f"fs-module-{n}" and n != "settings"], [])

    def test_catalog_check_wires_it_end_to_end(self):
        sheet, other = with_(**SHEET), with_(**{**SHEET, "id": "fs-y", "repo": "FreeSynergy-Net/fs-y"})
        gen.CTX.update(schema=2, caps=None, caps_file=None)
        gen.checks.check([sheet, other])
        self.assertEqual(gen.CTX["refused"], {"fs-x", "fs-y"})
        gen.checks.check([sheet])
        self.assertEqual(gen.CTX["refused"], set())
        gen.CTX["refused"] = set()


if __name__ == "__main__":
    unittest.main()
