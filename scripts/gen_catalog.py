#!/usr/bin/env python3
"""Writes catalog.xml (AppStream collection) from packages.toml and the public GitHub releases.

Pattern: Builder. No network except `gh api`; sha256 comes from the release's SHA256SUMS.txt, the signature of each
file is the `.asc` next to it. The catalog itself is signed by CI (see .github/workflows/sign.yml), never here.
"""
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import tomllib
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

HERE = __file__.rsplit("/scripts/", 1)[0] if "/scripts/" in __file__ else "."


def _load(*names):
    # by path, not by `import`: `python3 -I` and importlib loading do not have scripts/ on the module path
    for name in names:
        if name not in sys.modules:
            spec = importlib.util.spec_from_file_location(name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
            sys.modules[name] = mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
    return [sys.modules[n] for n in names]


schema, net, checks = _load("catalog_schema", "catalog_net", "catalog_check")
CTX, check, CapabilityListError, capabilities = checks.CTX, checks.check, checks.CapabilityListError, checks.capabilities
Skip, Draft, Transient, fetch = net.Skip, net.Draft, net.Transient, net.fetch

# The catalog is valid for this long; CI renews it twice a week (sign.yml), so several runs may fail before it lapses.
VALID_DAYS = 35


class Refused(Exception):
    """A sheet entry the grant rules refuse: skipped, the last signed entry is kept (fail closed)."""


def gh(path):
    done = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if done.returncode != 0:
        if "404" in done.stderr or "Not Found" in done.stderr:
            raise Skip(f"{path} does not exist (draft or unknown tag: drafts are invisible to the API token)")
        sys.exit(f"gh api {path} failed: {done.stderr.strip()}")
    return json.loads(done.stdout)


def sums(release):
    asset = next((a for a in release["assets"] if a["name"] == "SHA256SUMS.txt"), None)
    if asset is None:
        raise Skip(f"{release['tag_name']}: no SHA256SUMS.txt")
    text = subprocess.run(["curl", "-fsSL", asset["browser_download_url"]], check=True, capture_output=True, text=True).stdout
    return {line.split()[1].lstrip("*"): line.split()[0] for line in text.splitlines() if line.strip()}


def repo_file(repo, ref, path):
    """The text of one file of a public repository at a tag, or None when the tag has no such file. Any other failure is `Transient`."""
    done = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw", f"repos/{repo}/contents/{path}?ref={ref}"], capture_output=True, text=True)
    if done.returncode == 0:
        return done.stdout
    if "404" in done.stderr or "Not Found" in done.stderr:
        return None
    raise Transient(f"{repo} {ref}: {path} could not be read: {done.stderr.strip()}")


def repo_binary(repo, ref, path, target):
    """Write the bytes of one file of a public repository at a tag to `target` (a file under the working folder, never /tmp). True when written,
    False when the tag has no such file. Any other failure is `Transient`."""
    with open(target, "wb") as handle:
        done = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw", f"repos/{repo}/contents/{path}?ref={ref}"], stdout=handle, stderr=subprocess.PIPE)
    message = done.stderr.decode(errors="replace")
    if done.returncode == 0:
        return True
    os.remove(target)
    if "404" in message or "Not Found" in message:
        return False
    raise Transient(f"{repo} {ref}: {path} could not be read: {message.strip()}")


def types_fields_lines(file):
    """The lines `<KindName>TAB<field>:<basic word>` of `fs-blueprint types-fields FILE` (the command is named by FS_BLUEPRINT, default
    `fs-blueprint`); None when the command is not available or refuses the file."""
    command = os.environ.get("FS_BLUEPRINT", "fs-blueprint")
    try:
        done = subprocess.run([command, "types-fields", file], capture_output=True, text=True)
    except OSError as why:
        print(f"::warning title=catalog::{command} is not available: {why}")
        return None
    if done.returncode != 0:
        print(f"::warning title=catalog::{command} types-fields {file} failed: {done.stderr.strip()}")
        return None
    return done.stdout.splitlines()


def declared_fields(p):
    """`{KindName: [(name, basic)]}` from the package's own `catalog/types.bin` at its tag (the canonical TypeRegistry file), read by
    `fs-blueprint types-fields`: the fields of the kinds the package brings, in declared order. `{}` when the tag has no such file or the
    command is not available (not declared)."""
    target = f"types-{p['id']}.bin"
    if not repo_binary(p["repo"], p["tag"], "catalog/types.bin", target):
        return {}
    try:
        lines = types_fields_lines(target)
    finally:
        if os.path.exists(target):
            os.remove(target)
    out = {}
    for line in lines or []:
        kind, _, field = line.partition("\t")
        name, _, basic = field.partition(":")
        if not (kind and name and basic):
            print(f"::warning title=catalog: {p['id']}::types-fields line not understood, nothing of this entry is declared: {line!r}")
            return {}  # one malformed line drops the WHOLE declared part of the entry, never a half list
        if (name, basic) not in out.setdefault(kind, []):
            out[kind].append((name, basic))
    return {k: v for k, v in out.items() if v}


def _pascal(word):
    return "".join(w[:1].upper() + w[1:] for w in word.split("-"))


def from_blueprint(p):
    """`scaffold.toml` of a data-only program: its texts per language; the name as fs-blueprint writes it into the desktop entry."""
    text = repo_file(p["repo"], p["tag"], "scaffold.toml")
    if text is None:
        return None
    try:
        program = tomllib.loads(text)["program"]
        return {"name": _pascal(program["name"]), "summary": program.get("summary"), "description": program.get("description")}
    except (tomllib.TOMLDecodeError, KeyError, TypeError, AttributeError) as why:
        print(f"::warning title=catalog: {p['id']}::scaffold.toml not readable: {why}")
        return None


def from_desktop(p):
    """`packaging/net.freesynergy.<Name>.desktop` (freedesktop): Name and Comment with their `[language]` variants."""
    text = repo_file(p["repo"], p["tag"], f"packaging/net.freesynergy.{_pascal(p['id'].removeprefix('fs-'))}.desktop")
    if text is None:
        return None
    found, group = {"Name": {}, "Comment": {}}, ""
    for line in text.splitlines():
        if line.startswith("["):
            group = line.strip()
            continue
        m = re.match(r"^(Name|Comment)(?:\[([A-Za-z]+(?:_[A-Za-z]+)?)(?:@[^\]]*)?\])?\s*=\s*(.*\S)\s*$", line)
        if m and group == "[Desktop Entry]":
            found[m[1]][(m[2] or "en").replace("_", "-")] = m[3]
    return {"name": found["Name"], "summary": found["Comment"]}


# Where a program says its own texts, first hit wins. A new source is a new function in this list.
OWN_TEXTS = (from_blueprint, from_desktop)


def _plain_name(name):
    """The name a person reads: without the project prefix (`FreeSynergy.Tasks` is the id written long)."""
    return re.sub(r"^FreeSynergy[. ]", "", name)


def _staged(value, stage):
    """`value` with the stage word in front, in every language the text has (English where the stage has no such word)."""
    if isinstance(value, dict):
        words = dict(schema.texts(stage)) if isinstance(stage, dict) else {"en": stage}
        return {lang: f"{words.get(lang, words['en'])}: {text}" for lang, text in value.items()}
    return f"{stage['en'] if isinstance(stage, dict) else stage}: {value}"


def with_own_texts(p):
    """`p` with name, summary and description taken from the program's own data at its tag, in every language it ships. What the
    program does not say stays as packages.toml says it; nothing is translated here. A mirrored program (`upstream`) and a `component` (a frontend or part of
    a program: the program's texts are not its own) are left alone.
    `own_summary = false` keeps the short line of packages.toml (the program's own line says more than this version can do);
    `stage` (the program's word for how far it is) is put in front of summary and description."""
    out = dict(p)
    own = None
    if not p.get("upstream") and p.get("kind") != "component":
        own = next((found for found in (source(p) for source in OWN_TEXTS) if found), None)
    for field, value in (own or {}).items():
        if not value or (field == "summary" and p.get("own_summary") is False):
            continue
        why = schema.text_problem(value)
        if why:
            print(f"::warning title=catalog: {p['id']}::own {field} not used: {why}")
        else:
            out[field] = value
    if p.get("stage"):
        for field in ("summary", "description"):
            if out.get(field):
                out[field] = _staged(out[field], p["stage"])
    name = out["name"]
    out["name"] = {k: _plain_name(v) for k, v in name.items()} if isinstance(name, dict) else _plain_name(name)
    return out


# (file name ending, fs-format, platform): what the store's catalog reader (fs-packages-catalog) matches by arch and system.
NATIVE = [
    (".x86_64.rpm", "rpm", "x86_64-linux-gnu"),
    (".aarch64.rpm", "rpm", "aarch64-linux-gnu"),
    ("_amd64.deb", "deb", "x86_64-linux-gnu"),
    ("_arm64.deb", "deb", "aarch64-linux-gnu"),
    ("-windows-x86_64-setup.exe", "exe", "x86_64-windows-msvc"),
]


def entry(p):
    if not CTX.get("checked"):  # main has already checked (and warned) for every package
        check([p])
    if p["id"] in CTX.get("refused", ()):
        raise Refused(f"{p['id']}: the sheet grant is refused (see the warnings above)")
    release = gh(f"repos/{p['repo']}/releases/tags/{p['tag']}")
    if release.get("draft"):
        raise Draft(f"{p['repo']} {p['tag']} is still a draft; publish it first (drafts are not downloadable)")
    version = p["tag"].lstrip("v")
    if schema.is_sheet(p) and schema.code_assets(a["name"] for a in release["assets"]):  # floor: a sheet package carries no code
        raise Refused(f"{p['repo']} {p['tag']}: a sheet package carries no code, but the release has: {', '.join(schema.code_assets(a['name'] for a in release['assets']))}")
    wanted = p["asset"].format(version=version)
    asset = next((a for a in release["assets"] if a["name"] == wanted), None)
    if asset is None:
        raise Skip(f"{p['repo']} {p['tag']}: asset {wanted} not found")
    sig = next((a for a in release["assets"] if a["name"] == wanted + ".asc"), None)
    if sig is None:
        raise Skip(f"{wanted}: no .asc signature")
    sha_by_name = sums(release)
    sha = sha_by_name.get(wanted)
    if sha is None:
        raise Skip(f"{wanted}: not in SHA256SUMS.txt")
    q = quoteattr
    kind = p.get("kind", "program")
    main_format = p.get("format", "tar.gz")  # main file: tar.gz (default) or one noarch rpm (the store reads `fs:format`, no `platform` = selection: fits any machine; installing needs an rpm system)
    platform_attr = "" if wanted.endswith(".noarch.rpm") else ' platform="x86_64-linux-gnu"'
    # an rpm offer owns only the files of ITS package: `fs-x-simple-...` never rides on the offer `fs-x` (one offer = one package name)
    own_stem = wanted.split("-" + version)[0] if main_format == "rpm" else None
    # optional PNG icon: `icon = "https://..."` in packages.toml; its SHA-256 goes into the signed catalog
    icon_line = ""
    if p.get("icon"):
        data = picture(p["id"], "icon", p["icon"], p.get("icon_sha256"), icon=True)
        icon_line = f"\n    <icon type=\"remote\" fs-sha256=\"{hashlib.sha256(data).hexdigest()}\">{escape(p['icon'])}</icon>"
    shots = p.get("screenshot", [])
    hashes = [hashlib.sha256(picture(p["id"], f"screenshot[{i}]", s["url"], s.get("sha256"))).hexdigest() for i, s in enumerate(shots)]
    mediatypes = "".join(f"\n      <mediatype>{escape(m)}</mediatype>" for m in p.get("mediatypes", []))
    provides_line = f"\n    <provides>{mediatypes}\n    </provides>" if mediatypes else ""

    def size_line(n, kind_):
        return f"\n            <size type=\"{kind_}\">{n}</size>" if isinstance(n, int) and n >= 0 else ""

    # every native package of the release (rpm, deb, Windows setup.exe) per machine, each with its own signature: the
    # store takes the one of its own system. A file without a `.asc` or without a line in SHA256SUMS.txt is left out.
    native_lines = ""
    names = {x["name"] for x in release["assets"]}
    for a in sorted(release["assets"], key=lambda a: a["name"]):
        n = a["name"]
        if own_stem and n != wanted and not (n.startswith(own_stem + "-" + version) or n.startswith(own_stem + "_" + version)):
            continue
        if n == wanted:
            continue  # the main file is already the first artifact
        for suffix, fmt, platform in NATIVE:
            if n.endswith(suffix) and (n + ".asc") in names and n in sha_by_name:
                sig_url = next(x["browser_download_url"] for x in release["assets"] if x["name"] == n + ".asc")
                native_lines += f"""
          <artifact type="binary" platform="{platform}" fs-format="{fmt}" fs-signature={q(sig_url)}>
            <location>{escape(a['browser_download_url'])}</location>
            <checksum type="sha256">{sha_by_name[n]}</checksum>{size_line(a.get('size'), 'download')}
          </artifact>"""
    if kind == "server" and not native_lines:  # ADR 0077 section 3: a server enters the catalog only with a signed rpm or deb
        raise Skip(f"{p['repo']} {p['tag']}: a server needs a signed rpm or deb in the release (none with .asc and a line in SHA256SUMS.txt)")
    # releases: the current one (date from GitHub, change text from `history`), then the older ones named in `history`
    history = {h["version"]: h for h in p.get("history", [])}
    mine = history.get(version, {})
    date = mine.get("date") or str(release.get("published_at") or "")[:10]
    date_attr = f" date={q(date)}" if schema.DATE.match(date) else ""
    installed = (p.get("installed_size") or {}).get(version)
    older = ""
    for v in sorted((v for v in history if v != version), key=schema.tag_key, reverse=True):
        h = history[v]
        older += f"""
      <release version={q(v)} date={q(h['date'])}>{schema.release_description_xml(h['changes'])}
      </release>"""
    p = with_own_texts(p)
    component = f"""  <component type="{schema.KINDS[kind]}">
    <id>{escape(p['id'])}</id>{schema.translated_xml('name', p['name'])}{schema.translated_xml('summary', p['summary'])}{schema.description_xml(p)}
    <url type="homepage">https://github.com/{escape(p['repo'])}</url>{icon_line}{provides_line}{schema.replaces_xml(p)}{schema.requires_xml(p)}{schema.screenshots_xml(shots, hashes)}
    <releases>
      <release version={q(version)}{date_attr}>{schema.release_description_xml(mine.get('changes'))}
        <artifacts>
          <artifact type="binary"{platform_attr}>
            <location>{escape(asset['browser_download_url'])}</location>
            <checksum type="sha256">{sha}</checksum>{size_line(asset.get('size'), 'download')}{size_line(installed, 'installed')}
          </artifact>{native_lines}
        </artifacts>
      </release>{older}
    </releases>
    <custom>{schema.custom_values(dict(p, declared_fields=declared_fields(p)) if kind == 'component' else p, kind, main_format, sig['browser_download_url'])}
    </custom>
  </component>"""
    try:
        ET.fromstring(component)  # a catalog that is not well-formed XML would be signed and then refused by every store
    except ET.ParseError as why:
        sys.exit(f"{p['id']}: the generated entry is not well-formed XML: {why}")
    return component


def picture(pid, field, url, declared, icon=False):
    """The bytes of an icon or picture: an icon is a PNG of at most 1 MiB (SVG is refused, as in the store's icons.rs); a picture is
    PNG, JPEG or WebP. Must match the hash given in packages.toml when there is one."""
    data = fetch(url, schema.ICON_LIMIT if icon else schema.SCREENSHOT_LIMIT)
    if not (schema.icon_ok if icon else schema.image_ok)(data):
        sys.exit(f"{pid}: {field}: {url} is not {'a PNG icon (SVG is not accepted)' if icon else 'a PNG, JPEG or WebP picture'} (an error page?)")
    if declared and hashlib.sha256(data).hexdigest() != declared:
        sys.exit(f"{pid}: {field}: {url} does not match the given sha256 (the file changed)")
    return data


def still_allowed(old_block, package_id):
    """May the last signed entry stay? Not when it grants a module name the owned-name list now gives to another package, or the list is unreadable."""
    m = re.search(r'<value key="fs:module">([^<]*)</value>', old_block)
    if not m:
        return True
    reserved = CTX.get("reserved")
    return reserved is not None and not schema.foreign_names(m.group(1).split(","), package_id, reserved)


def previous(component_id):
    """The component block of this id from the catalog.xml that is already signed, or None."""
    try:
        with open(f"{HERE}/catalog.xml", encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    for block in re.findall(r"  <component .*?</component>", text, re.S):
        if f"<id>{escape(component_id)}</id>" in block:
            return block
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--capabilities" in sys.argv:  # --capabilities FILE: the capability list from a local file (offline)
        CTX["caps_file"] = sys.argv[sys.argv.index("--capabilities") + 1]
        args = [a for a in args if a != CTX["caps_file"]]
    retired = None
    if "--retired" in sys.argv:  # --retired FILE: retired-names.txt of fs-tool-release, to check replaced and given-out names against
        path = sys.argv[sys.argv.index("--retired") + 1]
        with open(path, encoding="utf-8") as f:
            retired = schema.parse_retired(f.read())
        args = [a for a in args if a != path]
    CTX["retired"] = retired
    with open(args[0] if args else f"{HERE}/packages.toml", "rb") as f:
        data = tomllib.load(f)
    packages = data["package"]
    checks.read_settings(data)
    check(packages)  # all findings at once, before any network use
    CTX["checked"] = True
    if "--check" in sys.argv:
        print(f"{len(packages)} packages checked, schema {CTX['schema']}: no errors")
        return
    blocks, skipped, drafts = [], 0, []
    for p in packages:
        try:
            blocks.append(entry(p))
        except Transient as why:
            # A failed download must never stop bump or sign: keep what the last signed catalog said for this package.
            old = previous(p["id"])
            skipped += 1
            if old:
                blocks.append(old)
            print(f"::warning title=catalog: {p['id']} download failed::{why}; " + ("kept the entry of the last signed catalog" if old else "no earlier entry, package left out this time"))
        except Refused as why:
            old = previous(p["id"])  # the last signed entry stays ...
            if old and not still_allowed(old, p["id"]):  # ... unless its grant now collides with the owned-name list (K2): then it goes
                print(f"::warning title=catalog: {p['id']} grant withdrawn::the last signed entry grants a name owned by another package (or the list is unreadable); it is not kept")
                old = None
            skipped += 1
            if old:
                blocks.append(old)
            print(f"::warning title=catalog: {p['id']} refused::{why}; " + ("kept the entry of the last signed catalog" if old else "no earlier entry, package left out"))
        except Skip as why:
            # A NEW tag that is not available yet (still a draft, files missing) is skipped. A tag the last signed catalog
            # already offered that has now vanished (release deleted or withdrawn) is an error: stay red, look at it.
            old = previous(p["id"])
            if old and f"<release version={quoteattr(p['tag'].lstrip('v'))}" in old:
                sys.exit(f"{p['id']} {p['tag']} was in the signed catalog but is gone now: {why}")
            skipped += 1
            if isinstance(why, Draft):
                drafts.append(f"{p['id']} {p['tag']}")
            # Keep what the last signed catalog said (an older version is better than a vanished program), and say so.
            if old:
                blocks.append(old)
            print(f"::warning title=catalog: {p['id']} skipped::{why}; " + ("kept the entry of the last signed catalog" if old else "no earlier entry, package left out"))
    if not blocks:
        sys.exit("no package could be listed - not writing an empty catalog")
    body = "\n".join(blocks)
    if skipped:
        print(f"{skipped} of {len(packages)} packages skipped (see warnings)")
    # Tags skipped ONLY because their release is a draft: scripts/verify-catalog.sh tolerates exactly these (a notice, not red).
    with open(f"{HERE}/catalog.drafts", "w") as f:
        f.write("".join(d + "\n" for d in drafts))
    # Freshness for the store: the serial only goes up (rollback), the catalog goes stale after VALID_DAYS (freeze).
    # CI regenerates and signs twice a week, so a mirror that keeps serving an old copy is refused after five weeks.
    serial = int(time.time())
    expires = serial + VALID_DAYS * 24 * 3600
    with open(f"{HERE}/catalog.xml", "w") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<components version="1.0" origin="freesynergy"{' fs-schema="2"' if CTX['schema'] >= 2 else ''} fs-serial="{serial}" fs-expires="{expires}">\n{body}\n</components>\n')


if __name__ == "__main__":
    main()
