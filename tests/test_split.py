"""One offer per package name: a release with several native packages (program and frontend) gives no target two files."""
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import support
from support import GOOD, S, gen, local_fetch

FILES = ["fs-x-0.0.2-linux-x86_64.tar.gz", "fs-x-0.0.2-1.x86_64.rpm", "fs-x_0.0.2-1_amd64.deb", "fs-x-0.0.2-windows-x86_64-setup.exe",
         "fs-x-simple-0.0.2-1.x86_64.rpm", "fs-x-simple_0.0.2-1_amd64.deb"]
NEEDS = [{"id": "fs-x-simple", "version": "{version}"}]
FRONT = dict(GOOD, id="fs-x-simple", kind="frontend", format="native", asset="fs-x-simple-{version}-1.x86_64.rpm")


def build(p):
    names = FILES + [f + ".asc" for f in FILES] + ["SHA256SUMS.txt"]
    release = {"tag_name": "v0.0.2", "draft": False, "published_at": "2026-11-12T08:00:00Z",
               "assets": [{"name": n, "browser_download_url": f"https://x/{n}", "size": 10} for n in names]}
    gen.CTX.update(schema=1, caps=support.CAPS, caps_file=None)
    with mock.patch.object(gen, "gh", lambda _: release), mock.patch.object(gen, "sums", lambda r: {n: "ab" * 32 for n in names}), \
            mock.patch.object(gen, "fetch", local_fetch), mock.patch.object(gen, "repo_file", lambda *_: None), \
            mock.patch.dict(gen.CTX, checked=True):  # as `main` does: the whole list is checked once, not one entry alone
        return ET.fromstring(gen.entry(p))


def files(component):
    return sorted(a.findtext("location").rsplit("/", 1)[1] for a in component.iter("artifact"))


class Split(unittest.TestCase):
    def test_the_program_keeps_only_its_own_files(self):
        c = build(dict(GOOD, needs=NEEDS))
        self.assertEqual(files(c), sorted(FILES[:4]))
        self.assertEqual([(i.text, i.get("version"), i.get("compare")) for i in c.findall("requires/id")], [("fs-x-simple", "0.0.2", "ge")])

    def test_the_frontend_has_only_its_native_files(self):
        c = build(FRONT)
        self.assertEqual(files(c), sorted(FILES[4:]))
        self.assertTrue(all(a.get("fs-format") and a.get("fs-signature") for a in c.iter("artifact")))
        keys = [v.get("key") for v in c.find("custom")]
        self.assertNotIn("fs:signature", keys)
        self.assertNotIn("fs:format", keys)

    def test_a_name_without_native_files_is_not_offered(self):
        with self.assertRaises(gen.Skip):
            build(dict(FRONT, id="fs-x-other"))

    def test_what_is_needed_must_be_an_entry(self):
        found = S.check_catalog([dict(GOOD, needs=NEEDS)])
        self.assertTrue(any(i.field == "needs" and i.error for i in found))
        self.assertFalse(S.check_catalog([dict(GOOD, needs=NEEDS), FRONT]))

    def test_the_last_entry_is_found_by_its_own_id(self):
        block = '  <component type="desktop-application">\n    <id>fs-x</id>\n    <requires>\n      <id>fs-x-simple</id>\n    </requires>\n  </component>'
        with mock.patch("builtins.open", mock.mock_open(read_data=block)):
            self.assertIsNone(gen.previous("fs-x-simple"))
            self.assertEqual(gen.previous("fs-x"), block)


if __name__ == "__main__":
    unittest.main()
