"""Shape check of the downloaded `generated-catalog` artifact, run by the job `sign` BEFORE anything is copied or signed.
Usage: python3 -I scripts/check_generated_shape.py DIR
The artifact comes from a job that built foreign code, so the files are data until proven otherwise: only catalog.xml,
its hash file and catalog.drafts may exist, all regular files (no symlink, no device, no other entry), catalog.xml has no
DOCTYPE/ENTITY (no entity tricks) and parses as XML. Exit 1 with one line per problem; nothing is changed."""
import os
import stat
import sys
import xml.etree.ElementTree as ET

ALLOWED = {"catalog.xml", "catalog.xml.sha256", "catalog.drafts"}
MAX_XML = 64 * 1024 * 1024  # a catalog is a few hundred kilobytes; this only stops absurd files


def kind(path):
    """'file', 'dir' or a word for anything else (a symlink is never followed)."""
    mode = os.lstat(path).st_mode
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISREG(mode):
        return "file"
    return "dir" if stat.S_ISDIR(mode) else "special file"


def walk_problems(path, label):
    """Everything below a directory must be a regular file or a directory (no symlink)."""
    out = []
    for name in sorted(os.listdir(path)):
        sub = os.path.join(path, name)
        k = kind(sub)
        if k == "dir":
            out += walk_problems(sub, f"{label}/{name}")
        elif k != "file":
            out.append(f"{label}/{name} is a {k}, not a regular file")
    return out


def check(root):
    """Returns the list of problems (empty = the shape is right)."""
    problems = []
    names = set(os.listdir(root))
    for extra in sorted(names - ALLOWED):
        problems.append(f"unexpected entry {extra}")
    for need in ("catalog.xml", "catalog.xml.sha256"):
        if need not in names:
            problems.append(f"{need} is missing")
    for name in sorted(names & ALLOWED):
        path = os.path.join(root, name)
        k = kind(path)
        if k == "dir" and name == "catalog.drafts":
            problems += walk_problems(path, name)
        elif k != "file":
            problems.append(f"{name} is a {k}, not a regular file")
    xml = os.path.join(root, "catalog.xml")
    if "catalog.xml" in names and kind(xml) == "file":
        if os.path.getsize(xml) > MAX_XML:
            problems.append("catalog.xml is absurdly large")
        else:
            with open(xml, "rb") as f:
                data = f.read()
            if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
                problems.append("catalog.xml has a DOCTYPE or ENTITY declaration")
            else:
                try:
                    ET.fromstring(data)
                except ET.ParseError as err:
                    problems.append(f"catalog.xml does not parse: {err}")
    return problems


def main(argv):
    if len(argv) != 2:
        print(__doc__.splitlines()[1], file=sys.stderr)
        return 2
    problems = check(argv[1])
    for p in problems:
        print(f"::error title=generated files have the wrong shape::{p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
