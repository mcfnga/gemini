"""Check every record in data/works/ before it can be merged.

    python pipeline/validate.py      # exit code 1 if anything is wrong

Runs on every pull request (.github/workflows/ci.yml).
"""
import re
import sys
from pathlib import Path

import yaml

STATUSES = {"draft-pdf", "draft-archive", "as-published", "reviewed", "published", "withdrawn"}
CANDIDATE_STATUSES = {"candidate", "rejected"}
CATNUM = re.compile(r"^\d+(\.\d+)+$")
# The site renders catalogue text as HTML. Nothing in the data may carry active content.
UNSAFE = re.compile(r"<\s*(script|iframe|object|embed|form|style|link|meta)\b|\bon[a-z]+\s*=\s*[\"']|javascript:", re.I)


def main():
    errors, seen = [], {}
    for p in sorted(Path("data/works").glob("*.yaml")):
        try:
            w = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as e:
            errors.append(f"{p}: invalid YAML ({e})")
            continue
        c = w.get("catnum")
        if not isinstance(c, str) or not CATNUM.match(c):
            errors.append(f"{p}: catnum must be a quoted string like \"12.3\", got {c!r}")
            continue
        if p.stem != c:
            errors.append(f"{p}: file name must match catnum {c}")
        if c in seen:
            errors.append(f"{p}: duplicate catnum, also in {seen[c]}")
        seen[c] = p
        if w.get("status") not in STATUSES:
            errors.append(f"{p}: status must be one of {sorted(STATUSES)}")
        if int(c.split(".")[0]) != w.get("artist_no"):
            errors.append(f"{p}: artist_no {w.get('artist_no')} does not match catnum {c}")
        for f in ("artist", "title"):
            if not w.get(f):
                errors.append(f"{p}: missing {f}")
        acc = w.get("nga_accession")
        if acc is not None and not isinstance(acc, list):
            errors.append(f"{p}: nga_accession must be a list")
    for p in sorted(Path("data/works/candidates").glob("*.yaml")):
        w = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if w.get("status") not in CANDIDATE_STATUSES:
            errors.append(f"{p}: candidates must have status candidate or rejected "
                          "(to accept one, give it a catnum and move it to data/works/)")
    for p in sorted(Path("data/content").glob("*.md")) + sorted(Path("data/works").rglob("*.yaml")):
        m = UNSAFE.search(p.read_text(encoding="utf-8"))
        if m:
            errors.append(f"{p}: contains active content ({m.group(0)!r}); remove it")
    for e in errors:
        print(e)
    print(f"{len(seen)} records checked, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
