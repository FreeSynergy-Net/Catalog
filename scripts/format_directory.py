"""The format directory of the catalog: families, order and assignments (data/format-directory.toml) and the checks of docs/format.md.

Pattern: Specification - every gate is a rule that adds a finding; nothing raises, whatever the data files say. Pure: no network.
The generator writes the result as ONE `<fs-directory>` element inside `<components>` (docs/format.md); a format OFFER (kind = format)
never creates a family and is checked against the table here."""
import re
import xml.etree.ElementTree as ET

from schema_base import CONTROL, MEDIATYPE, Issue, escape, is_str, lang_attr, quoteattr, text_problem, texts

KEY = re.compile(r"^[a-z0-9]+(?:[.-][a-z0-9]+)*\Z")  # gate 6: lower-case words joined by `-` or `.`
CLAIMS = ("read", "write", "detect", "convert")
LABEL = "format-directory"


def _issue(label, field, message):
    return Issue(True, label, field, message)


def _key_problem(value, bounds):
    if not (is_str(value) and KEY.match(value)):
        return "is not a key (lower-case words joined by `-` or `.`)"
    if len(value) > bounds["max_key_length"]:
        return f"is longer than {bounds['max_key_length']} characters"
    return None


def media_type_problem(value):
    """Gate 3: why `value` is not one concrete media type (None when it is)."""
    if not is_str(value):
        return "must be text like `image/png`"
    if "*" in value:
        return f"`{value}` is a wildcard: a media type names one type, never `*/*`, `*` or `image/*`"
    if not MEDIATYPE.match(value):
        return f"`{value}` is not a media type like `image/png`"
    return None


def family_issues(families, bounds):
    """Gates 1 and 6 on the table: unknown parent, cycle, parents first, depth, sizes, key syntax, titles (en and de)."""
    out, known = [], {}
    if not isinstance(families, list):
        return [_issue(LABEL, "family", "must be a list of tables ([[family]])")]
    if len(families) > bounds["max_families"]:
        out.append(_issue(LABEL, "family", f"{len(families)} families, the bound is {bounds['max_families']}"))
    entries = [f for f in families if isinstance(f, dict)]
    if len(entries) != len(families):
        out.append(_issue(LABEL, "family", "every family must be a table"))
    parents_of = {f["key"]: f.get("parents") for f in entries if is_str(f.get("key")) and isinstance(f.get("parents"), list)}
    for f in entries:
        key = f.get("key")
        problem = _key_problem(key, bounds)
        if problem:
            out.append(_issue(LABEL, "family.key", f"`{key}` {problem}"))
            continue
        where = f"family `{key}`"
        if key in known:
            out.append(_issue(LABEL, where, "is listed twice"))
            continue
        parents = f.get("parents")
        if not (isinstance(parents, list) and all(is_str(x) for x in parents)):
            out.append(_issue(LABEL, where, "`parents` must be a list of family keys (empty = a root family)"))
            continue
        if len(parents) > bounds["max_parents"] or len(set(parents)) != len(parents):
            out.append(_issue(LABEL, where, f"needs at most {bounds['max_parents']} different parents"))
        depth = 1
        for parent in parents:
            if parent in known:
                depth = max(depth, known[parent] + 1)
            elif parent == key or _reaches(parents_of, parent, key):
                out.append(_issue(LABEL, where, f"cycle: `{parent}` leads back to `{key}`"))
            elif parent in parents_of:
                out.append(_issue(LABEL, where, f"parent `{parent}` must be listed before it (parents first)"))
            else:
                out.append(_issue(LABEL, where, f"unknown parent `{parent}`"))
        if depth > bounds["max_depth"]:
            out.append(_issue(LABEL, where, f"is {depth} levels deep, the bound is {bounds['max_depth']}"))
        known[key] = depth
        title = f.get("title")
        why = text_problem(title) if isinstance(title, dict) else "must be a text object with `en` and `de`"
        if why:
            out.append(_issue(LABEL, where, f"title {why}"))
        elif not (is_str(title.get("de")) and title["de"].strip() and is_str(title["en"]) and title["en"].strip()):
            out.append(_issue(LABEL, where, "title needs a non-empty `en` and `de`"))
    return out


def _reaches(parents_of, start, target):
    """True when `target` is reachable from `start` through the parents lists."""
    seen, todo = set(), [start]
    while todo:
        key = todo.pop()
        if key == target:
            return True
        if key in seen:
            continue
        seen.add(key)
        todo += [p for p in parents_of.get(key) or [] if is_str(p)]
    return False


def format_issues(offer, families, bounds):
    """Gates 2, 3, 5, 6 on one format offer (kind = format): a family not in the table, a wildcard or too many media types, closed with writes."""
    label = offer.get("id") if is_str(offer.get("id")) else "?"
    out = []
    problem = _key_problem(offer.get("id"), bounds)
    if problem:
        out.append(_issue(label, "id", f"the format key {problem}"))
    names = offer.get("families", [])
    if not (isinstance(names, list) and all(is_str(n) for n in names)):
        out.append(_issue(label, "families", "must be a list of family keys"))
    else:
        if len(names) > bounds["max_parents"]:
            out.append(_issue(label, "families", f"names {len(names)} families, the bound is {bounds['max_parents']}"))
        for name in names:
            if name not in families:
                out.append(_issue(label, "families", f"`{name}` is not a family of the directory (a format never creates a family; ask for it in the Catalog)"))
    types = offer.get("mediatypes", [])
    if not isinstance(types, list) or not types:
        out.append(_issue(label, "mediatypes", "a format offers at least one media type"))
        types = []
    if len(types) > bounds["max_media_types"]:
        out.append(_issue(label, "mediatypes", f"{len(types)} media types, the bound is {bounds['max_media_types']}"))
    out += [_issue(label, "mediatypes", why) for why in map(media_type_problem, types) if why]
    claims = offer.get("claims", [])
    if not (isinstance(claims, list) and all(c in CLAIMS for c in claims)):
        out.append(_issue(label, "claims", f"must be a list of: {', '.join(CLAIMS)}"))
    for flag in ("reads", "writes"):
        if flag in offer and not isinstance(offer[flag], bool):
            out.append(_issue(label, flag, "must be true or false"))
    state = offer.get("open")
    if state is not None and _key_problem(state, bounds):
        out.append(_issue(label, "open", "must be a word like `open` or `closed`"))
    if state == "closed" and offer.get("writes") is True:
        out.append(_issue(label, "open", "a closed format must not be written (`open = \"closed\"` with `writes = true`)"))
    for field in ("endings", "shapes", "loses"):
        value = offer.get(field, [])
        if not (isinstance(value, list) and all(is_str(v) and v.strip() and not CONTROL.search(v) for v in value)):
            out.append(_issue(label, field, "must be a list of words"))
    if "standard" in offer and not (is_str(offer["standard"]) and offer["standard"].strip() and not CONTROL.search(offer["standard"])):
        out.append(_issue(label, "standard", "must be text"))
    return out


def assignment_issues(data, nodes, bounds):
    """Gate 4: one media type once, a node that offers it, an order list without repeats and without a missing node. Gate 3 on the media type."""
    out, taken = [], {}
    order = data.get("order", [])
    if not (isinstance(order, list) and all(is_str(n) for n in order)):
        out.append(_issue(LABEL, "order", "must be a list of node keys"))
        order = []
    if len(order) > bounds["max_order"]:
        out.append(_issue(LABEL, "order", f"{len(order)} nodes, the bound is {bounds['max_order']}"))
    for node in sorted({n for n in order if order.count(n) > 1}):
        out.append(_issue(LABEL, "order", f"`{node}` is listed more than once"))
    out += [_issue(LABEL, "order", f"`{n}` is not a format offer of this catalog") for n in dict.fromkeys(order) if n not in nodes]
    assign = data.get("assign", [])
    if not (isinstance(assign, list) and all(isinstance(a, dict) for a in assign)):
        return out + [_issue(LABEL, "assign", "must be a list of tables ([[assign]] with `mediatype` and `node`)")]
    for a in assign:
        mediatype, node = a.get("mediatype"), a.get("node")
        why = media_type_problem(mediatype)
        if why:
            out.append(_issue(LABEL, "assign", why))
            continue
        if mediatype in taken:
            out.append(_issue(LABEL, "assign", f"`{mediatype}` is assigned twice (`{taken[mediatype]}` and `{node}`)"))
        taken.setdefault(mediatype, node)
        if node not in nodes:
            out.append(_issue(LABEL, "assign", f"`{mediatype}` names `{node}`, which is not a format offer of this catalog"))
        elif mediatype not in nodes[node].get("mediatypes", []):
            out.append(_issue(LABEL, "assign", f"`{mediatype}` names `{node}`, which does not offer that media type"))
    return out


def check(data, packages, bounds):
    """All findings of the directory and of the format offers. `data` is the parsed data/format-directory.toml (or None), `bounds` the effective
    bounds. A format offer is checked even with no directory: with no table it can name no family."""
    families = (data or {}).get("family", [])
    out = family_issues(families, bounds) if families else []
    table = {f["key"] for f in families if isinstance(f, dict) and is_str(f.get("key"))}
    offers = [p for p in packages if isinstance(p, dict) and p.get("kind") == "format"]
    for offer in offers:
        out += format_issues(offer, table, bounds)
    nodes = {o["id"]: o for o in offers if is_str(o.get("id"))}
    if families:
        out += assignment_issues(data, nodes, bounds)
    elif data and (data.get("order") or data.get("assign")):
        out.append(_issue(LABEL, "order", "order or assignments without a family: the table is empty"))
    return out


def directory_xml(data):
    """The ONE `<fs-directory>` element (families with their titles, the order, the assignments), or "" when there is no family."""
    families = (data or {}).get("family", [])
    if not families:
        return ""
    out = ["  <fs-directory>"]
    for f in families:
        out.append(f"    <family key={quoteattr(f['key'])} parents={quoteattr(' '.join(f['parents']))}>")
        out += [f"      <title{lang_attr(lang)}>{escape(' '.join(t.split()))}</title>" for lang, t in texts(f["title"])]
        out.append("    </family>")
    out.append(f"    <order nodes={quoteattr(' '.join(data.get('order', [])))}/>")
    out += [f"    <assign mediatype={quoteattr(a['mediatype'])} node={quoteattr(a['node'])}/>" for a in data.get("assign", [])]
    out.append("  </fs-directory>")
    return "\n".join(out)


def root_issues(text, label="catalog.xml"):
    """A3-5 (anti-rollback needs data): a catalog that says schema 2 or carries a directory has a `fs-serial` that is a positive whole
    number (never read as 0), has `fs-issued` and `fs-expires` (digits only, expires strictly after issued; schema 1 may omit them), and carries at most one `<fs-directory>`. A catalog that does not parse is refused."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as why:
        return [_issue(label, "xml", f"is not well-formed: {why}")]
    out = []
    marked = root.get("fs-schema") == "2" or root.find("fs-directory") is not None
    if marked and not re.fullmatch(r"[1-9][0-9]*", root.get("fs-serial") or ""):
        out.append(_issue(label, "fs-serial", "a schema-2 catalog needs a serial (`fs-serial`, a positive whole number): the reader cannot refuse an older catalog without it"))
    issued, expires = root.get("fs-issued"), root.get("fs-expires")
    for name, value in (("fs-issued", issued), ("fs-expires", expires)):
        if value is not None and not re.fullmatch(r"[0-9]+", value):
            out.append(_issue(label, name, f"`{name}` is Unix seconds, digits only"))
    if marked:
        for name, value in (("fs-issued", issued), ("fs-expires", expires)):
            if value is None:
                out.append(_issue(label, name, f"a schema-2 catalog needs `{name}` (Unix seconds, digits only)"))
        if issued and expires and issued.isascii() and expires.isascii() and issued.isdigit() and expires.isdigit() and int(expires) <= int(issued):
            out.append(_issue(label, "fs-expires", "`fs-expires` must be strictly after `fs-issued`"))
    if len(root.findall("fs-directory")) > 1:
        out.append(_issue(label, "fs-directory", "more than one directory element"))
    if root.find("fs-directory") is not None and root.get("fs-schema") != "2":
        out.append(_issue(label, "fs-schema", "a catalog with a directory says `fs-schema=\"2\"`"))
    return out
