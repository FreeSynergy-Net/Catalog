"""The size and freshness limits of the catalog: data in data/catalog-policy.toml (table [limits]), a CEILING with a FLOOR in code.

Pattern: Specification - the policy file says how large an icon or a screenshot may be and for how many days a signed catalog is valid;
the code keeps a hard ceiling for each and takes the smaller value, so an edit of the file can lower a limit but never remove it or
raise it above the ceiling (a longer validity would widen the freeze window of an old catalog); the validity also has a floor (a catalog that lapses between two renewals freezes every store). Pure: no network."""
import os
import tomllib

# The hard ceilings of the code (security floor, not a setting).
HARD_CEILING = {
    "icon_bytes": 1024 * 1024,           # icons: PNG only (as fs-packages-engine/src/icons.rs)
    "screenshot_bytes": 5 * 1024 * 1024,
    "valid_days": 35,                    # the catalog goes stale after this many days (freeze)
}
# The floors of the code: a smaller validity is NOT the safe side. The signed catalog is renewed on Monday and Thursday, so a validity under
# two renewal gaps (8 days) lets the signature lapse between two renewals and every store freezes.
HARD_FLOOR = {"valid_days": 8}
TABLE = "limits"
POLICY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "catalog-policy.toml")


def effective_limits(policy):
    """`(limits, problems)` from the parsed policy file (or None when there is none): per name the smaller of the policy value and the
    hard ceiling. A name that is absent, zero, negative or not a whole number (a flag is not one) is a problem and the ceiling is
    used; a value above the ceiling is cut to it and reported, never taken."""
    table = policy.get(TABLE) if isinstance(policy, dict) else None
    if not isinstance(table, dict):
        return dict(HARD_CEILING), [f"catalog-policy.toml: the table [{TABLE}] is missing (the limits are data; the code takes no default for a missing limit)"]
    limits, problems = {}, []
    for name, ceiling in HARD_CEILING.items():
        value = table.get(name)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            problems.append(f"catalog-policy.toml: {name} must be a whole number of at least 1 (got {value!r}): a limit cannot be removed")
            limits[name] = ceiling
        elif value < HARD_FLOOR.get(name, 1):
            problems.append(f"catalog-policy.toml: {name} = {value} is below the hard floor {HARD_FLOOR[name]} of the code: raised to it")
            limits[name] = HARD_FLOOR[name]
        elif value > ceiling:
            problems.append(f"catalog-policy.toml: {name} = {value} is above the hard ceiling {ceiling} of the code: cut to {ceiling}")
            limits[name] = ceiling
        else:
            limits[name] = value
    for name in table:
        if name not in HARD_CEILING:
            problems.append(f"catalog-policy.toml: unknown limit `{name}`")
    return limits, problems


def load(path=POLICY):
    """The effective limits of the policy file at `path`; a missing or broken file or any problem stops the run (the generator signs
    what these limits allow, so a doubtful limit is never guessed)."""
    try:
        with open(path, "rb") as handle:
            policy = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise SystemExit(f"catalog-policy.toml: cannot be read: {error}")
    limits, problems = effective_limits(policy)
    if problems:
        raise SystemExit("\n".join(problems))
    return limits


LIMITS = load()
