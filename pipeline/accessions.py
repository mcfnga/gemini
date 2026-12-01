"""Parse the archived catalogue's "NGA Accession Number" field into a list.

Formats seen in the 2024 archive:
    1981.5.140                        single
    1990.27.51, 1990.27.52            list
    1985.47.43 - 1985.47.48           range
    1985.47.43 - 48                   range, short end
    1990.27.10.a, 1990.27.10.b        parts
    1989.55.21. a, b                  parts, short form
"""
import re

_PARTS = re.compile(r"(\d+(?:\.\d+)+)\.?\s*([a-z])\s*,\s*([a-z])")
_RANGE = re.compile(r"(\d+(?:\.\d+)*)\.(\d+)\s*-\s*(?:\1\.)?(\d+)")


def parse_accessions(value):
    value = (value or "").strip()
    if not value:
        return []
    m = _PARTS.fullmatch(value)
    if m:
        return [f"{m.group(1)}.{m.group(2)}", f"{m.group(1)}.{m.group(3)}"]
    out = []
    for part in re.split(r"\s*[;,]\s*", value):
        m = _RANGE.fullmatch(part)
        if m and int(m.group(3)) >= int(m.group(2)):
            out += [f"{m.group(1)}.{i}" for i in range(int(m.group(2)), int(m.group(3)) + 1)]
        elif part:
            out.append(re.sub(r"\s+", "", part))
    return list(dict.fromkeys(out))
