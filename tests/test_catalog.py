"""Tests for scripts/bump_catalog.py and the skip logic of scripts/gen_catalog.py. Run: python3 -I -m unittest discover -s tests"""
import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bump = load("bump_catalog")
gen = load("gen_catalog")

TOML = '''[[package]]
id = "fs-x"
name = "X"
summary = "s"
repo = "FreeSynergy-Net/fs-x"
tag = "v0.0.2"
asset = "fs-x-{version}-linux-x86_64.tar.gz"
'''
PKG = {"id": "fs-x", "repo": "FreeSynergy-Net/fs-x", "tag": "v0.0.2", "asset": "fs-x-{version}-linux-x86_64.tar.gz"}


def release(tag, draft=False, extra=()):
    names = [f"fs-x-{tag[1:]}-linux-x86_64.tar.gz", f"fs-x-{tag[1:]}-linux-x86_64.tar.gz.asc", "SHA256SUMS.txt", "SHA256SUMS.txt.asc", *extra]
    return {"tag_name": tag, "draft": draft, "assets": [{"name": n, "browser_download_url": f"https://x/{tag}/{n}"} for n in names]}


def sums(tag):
    return f"{'a' * 64}  fs-x-{tag[1:]}-linux-x86_64.tar.gz\n".encode()


class BumpTest(unittest.TestCase):
    def run_bump(self, releases, sig_ok=True, toml=TOML):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        path = os.path.join(d, "packages.toml")
        pathlib.Path(path).write_text(toml)
        by_tag = {r["tag_name"]: r for r in releases}

        def fetch(url):
            tag = url.split("/")[3]
            return sums(tag) if url.endswith("SHA256SUMS.txt") else b"sig"

        with mock.patch.object(bump, "PATH", path), mock.patch.object(bump, "gh", lambda _p: releases), \
                mock.patch.object(bump, "fetch", fetch), mock.patch.object(bump, "signed_by_project", lambda *_: sig_ok):
            bump.main()
        return pathlib.Path(path).read_text(), by_tag

    def test_takes_highest_complete(self):
        text, _ = self.run_bump([release("v0.0.3"), release("v0.0.5"), release("v0.0.4")])
        self.assertIn('tag = "v0.0.5"', text)

    def test_ignores_draft(self):
        text, _ = self.run_bump([release("v0.0.9", draft=True), release("v0.0.3")])
        self.assertIn('tag = "v0.0.3"', text)

    def test_never_older_and_idempotent(self):
        for rels in ([release("v0.0.1")], [release("v0.0.2")], []):
            text, _ = self.run_bump(rels)
            self.assertEqual(text, TOML)

    def test_incomplete_release_skipped_falls_back(self):
        broken = release("v0.0.4")
        broken["assets"] = [a for a in broken["assets"] if a["name"] != "SHA256SUMS.txt.asc"]
        text, _ = self.run_bump([broken, release("v0.0.3")])
        self.assertIn('tag = "v0.0.3"', text)

    def test_package_file_missing_asc(self):
        rel = release("v0.0.4")
        rel["assets"] = [a for a in rel["assets"] if a["name"] != "fs-x-0.0.4-linux-x86_64.tar.gz.asc"]
        with mock.patch.object(bump, "fetch", lambda url: sums("v0.0.4") if url.endswith("SHA256SUMS.txt") else b"sig"), \
                mock.patch.object(bump, "signed_by_project", lambda *_: True):
            self.assertIn(".asc is missing", bump.complete(PKG, rel))

    def test_a_release_without_a_required_platform_file_is_not_complete(self):
        pkg = {**PKG, "required_assets": ["fs-x-{version}-windows-x86_64.zip"]}
        win = "fs-x-0.0.4-windows-x86_64.zip"
        listing = lambda url: (sums("v0.0.4") + f"{'b' * 64}  {win}\n".encode()) if url.endswith("SHA256SUMS.txt") else b"sig"
        without = release("v0.0.4")
        with_zip = release("v0.0.4", extra=[win, win + ".asc"])
        with mock.patch.object(bump, "fetch", listing), mock.patch.object(bump, "signed_by_project", lambda *_: True):
            self.assertIn("required platform file", bump.complete(pkg, without))
            self.assertIsNone(bump.complete(pkg, with_zip))
            listed_not_attached = release("v0.0.4", extra=[win])
            self.assertIn(".asc is not attached", bump.complete(pkg, listed_not_attached))
        # the list of the release does not name it: not complete either, even if attached
        with mock.patch.object(bump, "fetch", lambda url: sums("v0.0.4") if url.endswith("SHA256SUMS.txt") else b"sig"), \
                mock.patch.object(bump, "signed_by_project", lambda *_: True):
            self.assertIn("not in SHA256SUMS.txt", bump.complete(pkg, with_zip))
        # a package without the key counts as before
        with mock.patch.object(bump, "fetch", lambda url: sums("v0.0.4") if url.endswith("SHA256SUMS.txt") else b"sig"), \
                mock.patch.object(bump, "signed_by_project", lambda *_: True):
            self.assertIsNone(bump.complete(PKG, without))

    def test_bad_signature_not_taken(self):
        text, _ = self.run_bump([release("v0.0.3")], sig_ok=False)
        self.assertEqual(text, TOML)

    def test_foreign_repo_ignored(self):
        evil = TOML.replace("FreeSynergy-Net/fs-x", "someone/fs-x")
        text, _ = self.run_bump([release("v0.0.9")], toml=evil)
        self.assertEqual(text, evil)


WRAPPER_TOML = TOML.replace('tag = "v0.0.2"', 'tag = "v26.11_2"\nupstream = "https://u.org/x"')


class BumpWrapperTest(unittest.TestCase):
    run_bump = BumpTest.run_bump

    def tag_after(self, current, tags, toml=None):
        base = toml or WRAPPER_TOML
        text, _ = self.run_bump([release(t) for t in tags], toml=base.replace("v26.11_2", current))
        return re.search(r'(?m)^tag = "([^"]*)"', text).group(1)

    def test_wrapper_takes_next_own_build_and_next_upstream(self):
        self.assertEqual(self.tag_after("v26.11_2", ["v26.11_2", "v26.11_2-fs2"]), "v26.11_2-fs2")
        self.assertEqual(self.tag_after("v26.11_2", ["v26.11_2-fs2", "v26.11_2-fs10", "v26.11_2-fs3"]), "v26.11_2-fs10")  # numeric, not text
        self.assertEqual(self.tag_after("v26.11_2-fs3", ["v26.11_3", "v26.11_2-fs4"]), "v26.11_3")  # newer upstream beats a later build
        self.assertEqual(self.tag_after("v26.11_2-fs3", ["v26.11_2", "v26.11_2-fs2"]), "v26.11_2-fs3")  # never lowered

    def test_upstream_order_is_numeric_token_by_token(self):
        # the upstream version is compared as it is (numbers left to right, `_` like `.`); the build number only breaks a tie
        self.assertEqual(self.tag_after("v26.11_2", ["v26.11_3"]), "v26.11_3")
        self.assertEqual(self.tag_after("v26.11_3", ["v26.11.1_1"]), "v26.11_3")  # 26.11.1_1 is older than 26.11_3 by upstream's own numbers
        self.assertEqual(self.tag_after("v1.9.0-fs5", ["v1.10.0"]), "v1.10.0")  # 10 > 9, not text order; a new upstream version beats any build
        self.assertEqual(self.tag_after("v1.0-fs5", ["v1.0.1"]), "v1.0.1")  # a longer upstream version is newer whatever the build number of the shorter one
        self.assertEqual(self.tag_after("v1.12.1", ["v1.12.1-fs2", "v1.12.0-fs9"]), "v1.12.1-fs2")

    def test_prerelease_order_table(self):
        # rpm/dpkg sense: `~` < word (rc, alpha) < end of version < number; numbers numeric; +build ignored
        key = bump.BASE.tag_key
        chain = [["v1.0~rc1", "v1.0-rc1", "v1.0", "v1.0.1"],
                 ["v1.0-alpha", "v1.0-beta", "v1.0-rc1", "v1.0-rc2", "v1.0-rc10", "v1.0"],
                 ["v26.11_2", "v26.11_3", "v27.0"], ["v1.0-fs2", "v1.0-fs10"], ["v1.1.1a", "v1.1.1"]]
        for c in chain:
            for lo, hi in zip(c, c[1:]):
                self.assertLess(key(lo), key(hi), (lo, hi))
        self.assertLess(key("v1.0-rc1-fs9"), key("v1.0"))  # the upstream version decides, not the build
        self.assertLess(key("v26.11_2-fs2"), key("v26.11_3"))
        self.assertEqual(key("v1.0+b5"), key("v1.0"))
        self.assertEqual(key("v1.0-rc1"), key("v1.0-RC1"))

    def test_bump_never_goes_from_final_to_rc(self):
        self.assertEqual(self.tag_after("v1.0-rc1", ["v1.0", "v1.0.1"]), "v1.0.1")
        self.assertEqual(self.tag_after("v1.0-rc1", ["v1.0"]), "v1.0")
        self.assertEqual(self.tag_after("v1.0", ["v1.0-rc2", "v1.0-rc1"]), "v1.0")
        self.assertEqual(self.tag_after("v1.0", ["v1.0~rc2"]), "v1.0")
        self.assertEqual(self.tag_after("v1.0-rc1", ["v1.0-rc2"]), "v1.0-rc2")
        self.assertEqual(self.tag_after("v1.0.1", ["v1.0-rc1"]), "v1.0.1")

    def test_only_ascii_digits_and_no_trailing_newline(self):
        for bad in ("v\uff12" + "6.11", "v26.11_2\n", "v26.11_2-fs2\n", "v1.0-fs\uff12"):
            self.assertIsNone(bump.BASE.WRAPPER_TAG.match(bad), bad)
        for bad in ("v1.2.3\n", "v\uff11.2.3"):
            self.assertIsNone(bump.BASE.TAG.match(bad), bad)
        self.assertIsNone(bump.BASE.VERSION.match("1.2.3\n"))
        self.assertIsNone(bump.BASE.VERSION.match("26.11_2\n"))
        self.assertIsNone(bump.BASE.SEMVER.match("1.2.3\n"))
        self.assertIsNotNone(bump.BASE.WRAPPER_TAG.match("v26.11_2-fs2"))  # counter-check
        # only the lower-case `-fs` is the suffix: `-Fs2` stays part of the upstream version (build 1)
        self.assertEqual(bump.BASE.WRAPPER_TAG.match("v1.0-Fs2").group(1, 2), ("1.0-Fs2", None))

    def test_families_are_not_mixed(self):
        # an own program (no `upstream`) takes only vX.Y.Z, a wrapper takes no tag of the other family's shape that is not a wrapper tag
        self.assertEqual(self.tag_after("v0.0.2", ["v0.0.3-fs2", "v26.11_9", "v0.0.3"], toml=TOML), "v0.0.3")
        self.assertEqual(self.tag_after("v0.0.2", ["v26.11_9"], toml=TOML), "v0.0.2")
        self.assertEqual(self.tag_after("v26.11_2", ["v26.12", "v26.11_2-fs0", "v26.11_2-fs1", "vx"]), "v26.12")

    def test_current_tag_of_the_wrong_family_is_skipped_with_a_warning(self):
        self.assertEqual(self.tag_after("v0.0.2", ["v0.0.5"], toml=TOML.replace('tag = "v0.0.2"', 'tag = "v0.0.2-fs2"')), "v0.0.2-fs2")


@unittest.skipUnless(shutil.which("gpg"), "gpg missing")
class SignatureTest(unittest.TestCase):
    def test_real_signature_wrong_key_is_refused(self):
        with tempfile.TemporaryDirectory() as home:
            os.chmod(home, 0o700)
            env = {**os.environ, "GNUPGHOME": home}
            subprocess.run(["gpg", "--batch", "--passphrase", "", "--quick-gen-key", "Test <t@example.org>", "ed25519", "sign", "never"],
                           env=env, check=True, capture_output=True)
            data = pathlib.Path(home, "d")
            data.write_bytes(b"hello")
            subprocess.run(["gpg", "--batch", "--armor", "--detach-sign", str(data)], env=env, check=True, capture_output=True)
            sig = pathlib.Path(home, "d.asc").read_bytes()
        # signed by a key that is not the pinned project key
        self.assertFalse(bump.signed_by_project(b"hello", sig))

    def test_key_file_has_the_pinned_fingerprint(self):
        out = subprocess.run(["gpg", "--batch", "--with-colons", "--show-keys", bump.KEY_FILE], capture_output=True, text=True).stdout
        self.assertIn(bump.FPR, out)


class GenSkipTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        (pathlib.Path(self.d) / "scripts").mkdir()
        gen.HERE = self.d

    def write(self, tag):
        pathlib.Path(self.d, "catalog.xml").write_text(
            f'<components>\n  <component type="x">\n    <id>fs-x</id>\n    <releases>\n      <release version="{tag}">\n      </release>\n    </releases>\n  </component>\n</components>\n')

    def test_previous_found(self):
        self.write("0.0.2")
        self.assertIn("<id>fs-x</id>", gen.previous("fs-x"))
        self.assertIsNone(gen.previous("fs-y"))

    def run_main(self, tag):
        pathlib.Path(self.d, "p.toml").write_text(TOML.replace("v0.0.2", tag))
        with mock.patch.object(gen, "entry", side_effect=gen.Skip("gone")), mock.patch("sys.argv", ["g", str(pathlib.Path(self.d, "p.toml"))]):
            gen.main()

    def test_new_unavailable_tag_is_skipped_keeps_previous(self):
        self.write("0.0.2")
        self.run_main("v0.0.3")  # would be "no package could be listed" without the kept entry
        self.assertIn('<release version="0.0.2">', pathlib.Path(self.d, "catalog.xml").read_text())

    def test_vanished_tag_is_an_error(self):
        self.write("0.0.2")
        with self.assertRaises(SystemExit) as r:
            self.run_main("v0.0.2")
        self.assertIn("was in the signed catalog", str(r.exception))


if __name__ == "__main__":
    unittest.main()
