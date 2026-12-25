"""The kinds of a package: data in data/kinds.toml, checked once when the generator starts.

Pattern: Specification - the file says which kinds exist and how each is written in the catalog; the code checks the file and keeps its own
closed list of component types it can write (a typo in the file can never produce a component type the stores do not know). Pure: no network."""
import os
import re
import tomllib

# The AppStream component types the generator writes (security floor, not a setting).
COMPONENT_TYPES = ("desktop-application", "addon", "service", "icon-theme", "console-application")
NAME = re.compile(r"^[a-z][a-z0-9-]*\Z")
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "kinds.toml")


def parse(data):
    """`(kinds, new_kinds, problems)` from the parsed file: `kinds` maps a name to its component type, in file order; `new_kinds` is the tuple of
    names marked `new`. A table that is missing or empty, a doubled name, a name of the wrong form, a component type outside the closed list,
    an unknown key, or a `new` that is no flag is a problem (and the kind is left out)."""
    rows = data.get("kind") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows:
        return {}, (), ["kinds.toml: the table [[kind]] is missing or empty (the kinds are data; the code takes no default)"]
    kinds, new, problems = {}, [], []
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            problems.append(f"kinds.toml: entry {index} is not a table")
            continue
        name, component, flag = row.get("name"), row.get("component"), row.get("new", False)
        for key in row:
            if key not in ("name", "component", "new"):
                problems.append(f"kinds.toml: entry {index}: unknown key `{key}`")
        if not isinstance(name, str) or not NAME.match(name):
            problems.append(f"kinds.toml: entry {index}: `name` must be lower-case letters, digits and `-` (got {name!r})")
            continue
        if name in kinds:
            problems.append(f"kinds.toml: the kind `{name}` is listed twice")
            continue
        if component not in COMPONENT_TYPES:
            problems.append(f"kinds.toml: `{name}`: `component` must be one of {', '.join(COMPONENT_TYPES)} (got {component!r})")
            continue
        if not isinstance(flag, bool):
            problems.append(f"kinds.toml: `{name}`: `new` must be true or false")
            continue
        kinds[name] = component
        if flag:
            new.append(name)
    return kinds, tuple(new), problems


def load(path=FILE):
    """`(kinds, new_kinds)` of the file at `path`; a missing or broken file or any problem stops the run (the generator signs what these kinds
    allow, so a doubtful kind is never guessed)."""
    try:
        with open(path, "rb") as handle:
            data = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise SystemExit(f"kinds.toml: cannot be read: {error}")
    kinds, new, problems = parse(data)
    if problems:
        raise SystemExit("\n".join(problems))
    return kinds, new
