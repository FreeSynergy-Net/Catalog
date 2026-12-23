"""The bounds of the format directory: data in data/catalog-policy.toml, a CEILING with a FLOOR in code (gate 7).

Pattern: Specification - the policy file says how big the directory may be; the code keeps its own hard ceiling and takes the smaller
value, so an edit of the file can lower a bound but never remove it. Pure: no network."""
import tomllib

# The hard ceilings of the code (security floor, not a setting): the policy value is cut to these, never raised above them.
HARD_CEILING = {
    "max_families": 256,
    "max_parents": 8,
    "max_depth": 8,
    "max_media_types": 64,
    "max_order": 4096,
    "max_key_length": 64,
}
TABLE = "format-directory"


def effective_bounds(policy):
    """`(bounds, problems)` from the parsed policy file (or None when there is none): per name the smaller of the policy value and the
    hard ceiling. A name that is absent, zero, negative, not a whole number (a flag is not one) is a problem; a value above the
    ceiling is cut to it and reported, never taken."""
    table = policy.get(TABLE) if isinstance(policy, dict) else None
    if not isinstance(table, dict):
        return dict(HARD_CEILING), [f"catalog-policy.toml: the table [{TABLE}] is missing (the bounds are data; the code takes no default for a missing bound)"]
    bounds, problems = {}, []
    for name, ceiling in HARD_CEILING.items():
        value = table.get(name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            problems.append(f"catalog-policy.toml: {name} must be a whole number of at least 1 (got {value!r}): a bound cannot be removed")
            bounds[name] = ceiling
        elif value > ceiling:
            problems.append(f"catalog-policy.toml: {name} = {value} is above the hard ceiling {ceiling} of the code: cut to {ceiling}")
            bounds[name] = ceiling
        else:
            bounds[name] = min(value, ceiling)
    for name in table:
        if name not in HARD_CEILING:
            problems.append(f"catalog-policy.toml: unknown bound `{name}`")
    return bounds, problems


def load(path):
    """Parsed policy file, or None when the file does not exist."""
    try:
        with open(path, "rb") as handle:
            return tomllib.load(handle)
    except FileNotFoundError:
        return None
