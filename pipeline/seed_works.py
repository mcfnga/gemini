"""Create the editable catalogue records in data/works/.

    python pipeline/seed_works.py

One YAML file per catalogue entry, named by catalogue number (data/works/1.1.yaml).
These files are the curated master copy and are edited by hand from here on.

Safety rules (so re-running is always safe):
  * a file that does not exist is created
  * a file whose status is `draft-pdf` is upgraded when archive data is available
  * any other file (status `draft-archive`, `reviewed`, `published` ...) is never touched

Also writes data/works/candidates/*.yaml for Gemini editions in the NGA collection
that are not in the 1966-2007 catalogue (status `candidate`, catnum blank). A curator
accepts one by assigning a catalogue number, moving it to data/works/ and changing its status.
"""
import csv
import json
import re
from pathlib import Path

import yaml

WORKS = Path("data/works")
CAND = WORKS / "candidates"
FIELD_ORDER = ["catnum", "status", "sort", "artist_no", "artist", "series", "title",
               "dates", "gemini", "nga_accession", "specifications", "colors_or_sequence",
               "dimensions", "support", "edition", "collaboration", "copyright_line",
               "images", "notes", "source"]


class Dumper(yaml.SafeDumper):
    pass


Dumper.add_representer(str, lambda d, s: d.represent_scalar(
    "tag:yaml.org,2002:str", s, style='"' if re.fullmatch(r"[\d.]+", s) else None))


def dump(rec):
    ordered = {k: rec[k] for k in FIELD_ORDER if k in rec}
    ordered.update({k: v for k, v in rec.items() if k not in ordered})
    return yaml.dump(ordered, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=100)


def from_pdf(row):
    return {
        "catnum": row["catnum"], "status": "draft-pdf", "sort": int(row["position"]),
        "artist_no": int(row["artist_no"]), "artist": row["artist"], "title": row["title"],
        "dates": {"publication": row["pub_year"] or None},
        "source": {"pdf_index": f"page {row['index_page']}",
                   "archive_url": row["archive_record_url"]},
    }


def from_archive(row, arc):
    f = arc["fields"]
    rec = from_pdf(row)
    rec.update({
        "status": "draft-archive",
        "artist": f.get("artist", rec["artist"]), "series": f.get("series"),
        "title": f.get("title", rec["title"]),
        "dates": {"start": f.get("start_date"), "signature": f.get("signature_date"),
                  "publication": f.get("publication_date") or rec["dates"]["publication"]},
        "gemini": {"work_number": f.get("gemini_work_number"),
                   "sequence_number": f.get("gemini_sequence_number")},
        "nga_accession": [a.strip() for a in re.split(r"[;,]", f.get("nga_accession") or "") if a.strip()],
        "specifications": f.get("specifications"), "colors_or_sequence": f.get("colors_or_sequence"),
        "dimensions": f.get("dimensions"), "support": f.get("support"), "edition": f.get("edition"),
        "collaboration": {"supervision": f.get("collaboration_supervision"),
                          "processing_proofing": f.get("processing_proofing"),
                          "edition_printing": f.get("edition_printing")},
        "copyright_line": arc.get("copyright_line") or None,
        "images": {"archive": arc.get("images", []), "count": arc.get("image_count")},
    })
    if arc.get("extra_fields"):
        rec["extra_fields"] = arc["extra_fields"]
    if f.get("catnum") and f["catnum"] != row["catnum"]:
        rec["notes"] = f"CHECK: archive page shows catalogue number {f['catnum']}"
    return rec


def candidates(nga_path):
    objs = json.loads(Path(nga_path).read_text())
    out = []
    for o in objs:
        if (o["cr_numbers"] or o.get("cr_citation_unparsed") or o["isvirtual"]
                or "publisher" not in o["gemini_roles"] or o["impression_type"]
                or o["classification"] not in ("Print", "Sculpture", "Portfolio", "Volume")):
            continue
        out.append({
            "catnum": None, "status": "candidate", "artist": o["attribution"], "title": o["title"],
            "dates": {"publication": str(o["beginyear"]) if o["beginyear"] else None},
            "nga_accession": [o["accessionnum"]], "specifications": o["medium"],
            "dimensions": o["dimensions"],
            "notes": "Gemini edition in the NGA collection, not in the 1966-2007 catalogue. "
                     "Curator to confirm, assign a catalogue number and complete.",
            "source": {"nga_open_data": o["nga_url"]},
        })
    return out


def main():
    rows = list(csv.DictReader(open("data/source/pdf_index.csv", encoding="utf-8")))
    arc_path = Path("data/source/archive_records.json")
    arcs = {r["position"]: r for r in json.loads(arc_path.read_text())} if arc_path.exists() else {}
    WORKS.mkdir(parents=True, exist_ok=True)
    made = upgraded = kept = 0
    for row in rows:
        p = WORKS / f"{row['catnum']}.yaml"
        arc = arcs.get(int(row["position"]))
        if p.exists():
            status = (yaml.safe_load(p.read_text()) or {}).get("status")
            if status == "draft-pdf" and arc:
                p.write_text(dump(from_archive(row, arc)), encoding="utf-8")
                upgraded += 1
            else:
                kept += 1
            continue
        p.write_text(dump(from_archive(row, arc) if arc else from_pdf(row)), encoding="utf-8")
        made += 1
    CAND.mkdir(exist_ok=True)
    nc = 0
    for c in candidates("data/nga/objects.json"):
        p = CAND / f"nga-{re.sub(r'[^0-9A-Za-z]+', '-', c['nga_accession'][0])}.yaml"
        if not p.exists():
            p.write_text(dump(c), encoding="utf-8")
            nc += 1
    print(f"works: {made} created, {upgraded} upgraded from archive, {kept} left untouched; "
          f"{nc} new candidates ({len(arcs)} archive records available)")


if __name__ == "__main__":
    main()
