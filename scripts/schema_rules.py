"""Format 2, part 2: `validate` (Specification: every rule adds a finding; nothing raises, whatever is in packages.toml)."""
import re
from difflib import get_close_matches

from schema_base import CONTROL, FEATURE_KEY, KINDS, MEDIATYPE, NEW_KINDS, SEMVER, TAG, WRAPPER_TAG, Ctx, Issue, is_str, parse_capability
from schema_rules_content import (check_history, check_icon, check_origin, check_screenshots, check_text, check_wiki)


def capability_list(c, value, field, caps):
    """Checks one list of capability names; returns the names. A form error is ALWAYS an error; a name that is not in the list
    is an error in schema 2 and a warning in schema 1 (the signing run must not stop for an old file)."""
    if value is None:
        return []
    if not isinstance(value, list):
        c.err(field, 'must be a list of capabilities, e.g. ["people.persons 1.2"]')
        return []
    names = []
    for item in value:
        parsed = parse_capability(item)
        if parsed is None:
            c.err(field, f"`{item}` is not a capability (name, or name and level `major.minor`)")
            continue
        name = parsed[0]
        if name in names:
            c.err(field, f"`{name}` is listed twice")
        names.append(name)
        if caps is None:
            continue
        if name not in caps:
            near = get_close_matches(name, caps, n=1)
            hint = f"; did you mean `{near[0]}`?" if near else ""
            (c.err if c.schema >= 2 else c.warn)(field, f"`{name}` is not in the capability list of fs-kernel-interfaces (schema/capabilities.txt){hint}")
        elif caps[name] != "stable":
            c.warn(field, f"`{name}` is {caps[name]}: named in fs-kernel-interfaces, the interface is not built yet")
    return names


def check_capabilities(c, p, caps):
    named = {f: capability_list(c, p.get(f), f, caps) for f in ("provides", "requires", "recommends")}
    for name in set(named["provides"]) & (set(named["requires"]) | set(named["recommends"])):
        c.warn("requires", f"`{name}` is both offered and needed by the same package")
    feats = p.get("feature", [])
    if not isinstance(feats, list):
        c.err("feature", "must be a list of tables ([[package.feature]])")
        feats = []
    seen = set()
    for i, f in enumerate(feats):
        where = f"feature[{i}]"
        if not isinstance(f, dict) or not (is_str(f.get("key")) and FEATURE_KEY.match(f["key"])):
            c.err(where, "needs `key` as text (lower-case letters, digits, `-`)")
            continue
        if f["key"] in seen:
            c.err(where, f"feature `{f['key']}` is listed twice")
        seen.add(f["key"])
        if f.get("name") is not None and not (is_str(f["name"]) and f["name"].strip()):
            c.err(where, "`name` must be text")
        for field in ("provides", "requires", "recommends"):
            capability_list(c, f.get(field), f"feature `{f['key']}` {field}", caps)
    mt = p.get("mediatypes", [])
    if not isinstance(mt, list) or not all(is_str(m) and MEDIATYPE.match(m) for m in mt):
        c.err("mediatypes", "must be a list of media types like `text/calendar`")
    return named


def validate(p, caps=None, schema=1):
    """Every finding of one package table. `schema` 2 (set at the top of packages.toml) makes the rules of format 2 errors;
    with 1 they are warnings. `caps` is the capability list (parse_capabilities); None = names are not checked."""
    own = p.get("schema", 1)
    if isinstance(own, bool) or own not in (1, 2):
        own = 1
        bad_schema = True
    else:
        bad_schema = False
    schema = max(schema, own)  # a package may ask for format 2 alone (`schema = 2` in its table): its format-2 rules are errors
    c = Ctx(p["id"] if is_str(p.get("id")) and p["id"].strip() else "?", schema)
    if bad_schema:
        c.err("schema", "must be 1 or 2")
    for key in ("id", "name", "summary", "repo", "tag", "asset"):
        if not is_str(p.get(key)) or not p[key].strip():
            c.err(key, "required text is missing")
    if is_str(p.get("id")) and not re.match(r"^[a-z0-9][a-z0-9-]*$", p["id"]):
        c.err("id", "must be lower-case letters, digits and `-`")
    if is_str(p.get("tag")) and not TAG.match(p["tag"]):
        if not WRAPPER_TAG.match(p["tag"]):
            c.err("tag", f"`{p['tag']}` is not vMAJOR.MINOR.PATCH (own program) or v<upstream version>[-fs<N>] (wrapper, N >= 2)")
        elif not p.get("upstream"):
            c.err("tag", f"`{p['tag']}` is a wrapper tag (upstream version, optional -fs<N>): it needs `upstream`; an own program uses vMAJOR.MINOR.PATCH")
    kind = p.get("kind", "program")
    if not (is_str(kind) and kind in KINDS):
        c.err("kind", f"must be one of: {', '.join(KINDS)}")
    fmt = p.get("format", "tar.gz")
    if fmt not in ("tar.gz", "rpm", "native"):
        c.err("format", "must be `tar.gz` (default), `rpm` or `native`")
    elif fmt == "native" and not (is_str(p.get("asset")) and p["asset"].endswith((".rpm", ".deb"))):
        c.err("format", "`native` (no main file) needs `asset` naming one of the native packages (`.rpm` or `.deb`)")
    elif fmt == "rpm" and not (is_str(p.get("asset")) and p["asset"].endswith(".noarch.rpm")):
        c.err("format", "`rpm` as main file needs `asset` ending in `.noarch.rpm` (per-machine rpm files come by themselves next to a tar.gz)")
    for key in ("name", "summary"):
        if is_str(p.get(key)) and CONTROL.search(p[key]):
            c.err(key, "contains a character that XML does not allow")
    check_text(c, "description", p.get("description"), "the text description is the fallback of the store and is required")
    if "stage" in p:
        stage = p["stage"]
        if not (is_str(stage) and stage.strip() or isinstance(stage, dict) and is_str(stage.get("en")) and all(is_str(v) and v.strip() and not CONTROL.search(v) for v in stage.values())):
            c.err("stage", "must be a word or a table of language = word with `en`")
    if "own_summary" in p and not isinstance(p["own_summary"], bool):
        c.err("own_summary", "must be true or false")
    check_icon(c, p)
    check_origin(c, p)
    named = check_capabilities(c, p, caps)
    check_wiki(c, p)
    check_screenshots(c, p)
    check_history(c, p)
    check_kind(c, p, kind, named)
    check_replaces(c, p)
    check_needs(c, p)
    return c.issues


def check_kind(c, p, kind, named):
    """Kinds the first stores do not know need format 2 and a minimum store version; and per kind what must be said."""
    if kind in NEW_KINDS:
        if c.schema < 2:
            c.err("kind", f"`{kind}` is only written with `schema = 2` in packages.toml (older stores do not know it)")
        if not p.get("min_store"):
            c.err("min_store", f"`{kind}` needs `min_store` (the first fs-packages version that reads this kind, e.g. \"0.0.13\"); put such packages into the real catalog only AFTER that store is released")
    if p.get("min_store") is not None and not (is_str(p["min_store"]) and SEMVER.match(p["min_store"])):
        c.err("min_store", "must be a version MAJOR.MINOR.PATCH")
    if kind in ("program", "server") and not named["provides"]:
        c.need("provides", f"a {kind} says what it offers (a name of the capability list)")
    if kind == "frontend" and not named["requires"]:
        c.need("requires", "a frontend says which interface it needs")


ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def check_replaces(c, p):
    """`replaces = ["old-id"]` (ADR 0080, schema 2): the ids this package took over from (a renamed program). One package alone:
    a list of ids, each once, none the package's own id. The check against the other entries is `check_catalog`."""
    value = p.get("replaces")
    if value is None:
        return
    if c.schema < 2:
        c.err("replaces", "is only written with `schema = 2` in packages.toml (older stores do not know it)")
    if not isinstance(value, list) or not value:
        c.err("replaces", 'must be a non-empty list of ids, e.g. ["fs-wiki"]')
        return
    seen = set()
    for old in value:
        if not (is_str(old) and ID_RE.match(old)):
            c.err("replaces", f"`{old}` is not an id (lower-case letters, digits and `-`)")
            continue
        if old in seen:
            c.err("replaces", f"`{old}` is listed twice")
        elif old == p.get("id"):
            c.err("replaces", f"`{old}` is the id of this package itself")
        seen.add(old)


def check_needs(c, p):
    """`needs = [{ id = "fs-x-simple", version = "{version}" }]`: other entries this one cannot be installed without (AppStream
    `<requires><id>`, at least that version; `{version}` is the version of this entry). Not `requires`, the capability list."""
    value = p.get("needs")
    if value is None:
        return
    ok = isinstance(value, list) and value and all(
        isinstance(n, dict) and set(n) == {"id", "version"} and is_str(n["id"]) and ID_RE.match(n["id"]) and n["id"] != p.get("id")
        and is_str(n["version"]) and (n["version"] == "{version}" or SEMVER.match(n["version"])) for n in value)
    if not ok:
        c.err("needs", 'must be a non-empty list like [{ id = "fs-x-simple", version = "{version}" }] naming other entries')


def parse_retired(text):
    """The names on the left of `old -> new  # reason` lines of retired-names.txt (fs-tool-release, scripts/): given up, never given out again."""
    names = set()
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if "->" in line:
            names.add(line.split("->", 1)[0].strip())
    return names


def check_catalog(packages, retired=None):
    """Findings across the entries. A name in `replaces` is an id the catalog gave up: it must not also be an entry of its own, and
    only one entry may take it over. With the retired list (`retired` = set from parse_retired): an entry's id must not be a retired
    name (a retired name is never given out again), and a replaced name that is not on the list is a warning (not an error: the list
    belongs to fs-tool-release and may lag)."""
    issues = []
    ids = [p["id"] for p in packages if isinstance(p, dict) and is_str(p.get("id"))]
    for i in sorted({x for x in ids if ids.count(x) > 1}):
        issues.append(Issue(True, i, "id", "is the id of more than one entry"))
    for p in packages:  # what an entry needs must be offered by this catalog, else nobody can install it
        for n in (p.get("needs") if isinstance(p, dict) and isinstance(p.get("needs"), list) else []):
            if isinstance(n, dict) and is_str(n.get("id")) and n["id"] not in ids:
                issues.append(Issue(True, p.get("id", "?"), "needs", f"`{n['id']}` is not an entry of this catalog"))
    taken = {}
    for p in packages:
        if not isinstance(p, dict) or not is_str(p.get("id")) or not isinstance(p.get("replaces"), list):
            continue
        for old in p["replaces"]:
            if not is_str(old):
                continue
            if old in ids:
                issues.append(Issue(True, p["id"], "replaces", f"`{old}` is also an entry of its own (a replaced name must leave the catalog)"))
            if old in taken and taken[old] != p["id"]:
                issues.append(Issue(True, p["id"], "replaces", f"`{old}` is already replaced by `{taken[old]}`"))
            taken.setdefault(old, p["id"])
            if retired is not None and old not in retired:
                issues.append(Issue(False, p["id"], "replaces", f"`{old}` is not in retired-names.txt (fs-tool-release); record the rename there"))
    if retired is not None:
        for i in ids:
            if i in retired:
                issues.append(Issue(True, i, "id", "is a retired name (retired-names.txt): it is never given out again"))
    return issues
