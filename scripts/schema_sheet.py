"""Format 2, part 4: sheet-only modules (CUT-installer-catalog section 10, D3). Pure: no network, no files.

Pattern: Specification. The signed entry of a package GRANTS the module name(s) it may serve (`module`), says who serves them
(`served-by = "fs-object-host"`) and its sort (`module-kind = "sheet"`). A sheet is data: the package carries NO code, and a name
that is reserved or already granted to another package is never granted. Every refusal is a reason text; the caller turns it into a
warning that SKIPS the entry (fail closed: the last signed entry stays), never into a stopped run."""
import re
import tomllib

from schema_base import is_str

OBJECT_HOST = "fs-object-host"  # the one program that serves sheets (a fact of the standard, not a setting)
NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")  # module names are allocated like package names
FIELDS = ("module", "served-by", "module-kind")
# Floor: what a sheet package may ship. Only data counts as data: a main file that is a noarch rpm, signatures, checksum and text files.
# Anything else (an arch rpm, deb, exe, msi, so, dll, wasm, a tarball ...) is treated as code: an allow-list, so a new kind of file is
# refused until a person adds it here on purpose.
DATA_SUFFIXES = (".noarch.rpm", ".noarch.rpm.asc", "SHA256SUMS.txt", "SHA256SUMS.txt.asc")


def is_sheet_entry(p):
    """Does the entry say anything about the sheet words? (a package without them is outside this check, unchanged)."""
    return isinstance(p, dict) and any(k in p for k in FIELDS)


def is_sheet(p):
    return isinstance(p, dict) and p.get("module-kind") == "sheet"


def module_names(p):
    """The granted names as a list (a single text is one name); [] when the value is not a valid text or list of texts."""
    value = p.get("module")
    if is_str(value):
        return [value]
    if isinstance(value, list) and value and all(is_str(v) for v in value):
        return list(value)
    return []


def is_data_asset(name):
    """True when the file name is one a sheet package may carry (see DATA_SUFFIXES)."""
    return is_str(name) and name.endswith(DATA_SUFFIXES)


def code_assets(names):
    """The names of a release that are not data: a sheet package with any of them is refused."""
    return sorted(n for n in names if not is_data_asset(n))


def sheet_problems(p):
    """[(field, reason)] of one entry that uses the sheet words; [] for an entry without them or a good sheet."""
    if not is_sheet_entry(p):
        return []
    out = []
    if p.get("module-kind") != "sheet":
        out.append(("module-kind", "must be `sheet` when `module` or `served-by` is given (the grant needs the sort word)"))
    if p.get("served-by") != OBJECT_HOST:
        out.append(("served-by", f"must be `{OBJECT_HOST}`: a sheet is served by the object host, never by code of its own package"))
    names = module_names(p)
    if not names:
        out.append(("module", 'must be a module name or a non-empty list of names, e.g. "recipe-sheet"'))
    for n in names:
        if not NAME.match(n):
            out.append(("module", f"`{n}` is not a module name (lower-case letters, digits and `-`)"))
    if len(set(names)) != len(names):
        out.append(("module", "a name is listed twice"))
    asset = p.get("asset")
    if p.get("module-kind") == "sheet" and not (is_str(asset) and asset.endswith(".noarch.rpm")):
        out.append(("asset", "a sheet package carries no code: its main file must be a `.noarch.rpm` (a binary or library is refused)"))
    return out


def parse_reserved(text):
    """The owned module names from the text of data/reserved-modules.toml: {module name: owning package id}.
    Raises ValueError when the file is not a table `[owners]` of name = "package id"."""
    try:
        owners = tomllib.loads(text).get("owners")
    except tomllib.TOMLDecodeError as why:
        raise ValueError(f"reserved-modules.toml is not valid TOML: {why}") from why
    if not (isinstance(owners, dict) and owners and all(is_str(n) and NAME.match(n) and is_str(o) and NAME.match(o) for n, o in owners.items())):
        raise ValueError("reserved-modules.toml: `[owners]` must be a non-empty table of module name = owning package id")
    return dict(owners)


def foreign_names(names, package_id, reserved):
    """The names among `names` that are owned by a package other than `package_id` (`reserved` is the {name: owner} table)."""
    return [n for n in names if n in reserved and reserved[n] != package_id]


def claim_problems(packages, reserved):
    """{package id: [(field, reason)]} across entries: a reserved name, or a name two packages both claim (NEITHER gets it: no first-wins).
    `reserved` is the {name: owner} table, or None when the list could not be read (every sheet package is then refused)."""
    sheets = [p for p in packages if is_sheet(p) and is_str(p.get("id"))]
    out, claimants = {}, {}
    for p in sheets:
        for n in module_names(p):
            claimants.setdefault(n, []).append(p["id"])
    for p in sheets:
        found = out.setdefault(p["id"], [])
        if reserved is None:
            found.append(("module", "the reserved-name list could not be read: no sheet is granted a name"))
            continue
        for n in module_names(p):
            if n in foreign_names([n], p["id"], reserved):
                found.append(("module", f"`{n}` is owned by `{reserved[n]}` (data/reserved-modules.toml): only that package may be granted it"))
            others = sorted(set(claimants[n]) - {p["id"]})
            if others:
                found.append(("module", f"`{n}` is also claimed by {', '.join(others)}: no package is granted it until one claim is withdrawn"))
    return {k: v for k, v in out.items() if v}
