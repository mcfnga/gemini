"""Extract Gemini G.E.L. objects from the NGA open data repository.

    python pipeline/sync_nga.py /path/to/opendata/data

Writes data/nga/objects.json (generated; never edit by hand) and prints a
change summary versus the previous file. Run nightly by .github/workflows/sync-nga.yml.

An object is included if any of these hold:
  * its bibliography cites the Gemini G.E.L. Online Catalogue Raisonné
  * Gemini G.E.L. (constituent 297) is linked to it in any role (publisher, donor ...)
  * its credit line mentions Gemini G.E.L.

Source: https://github.com/NationalGalleryOfArt/opendata (CC0).
"""
import argparse
import json
import re
import sys
from pathlib import Path

import pandas as pd

GEMINI_CONSTITUENT = 297
CR_CITATION = "Gemini G.E.L. Online Catalogue"
OBJ_URL = "https://www.nga.gov/collection/art-object-page.{}.html"
OBJ_COLS = ["objectid", "accessionnum", "title", "displaydate", "beginyear", "endyear",
            "medium", "dimensions", "inscription", "markings", "attribution", "creditline",
            "classification", "subclassification", "parentid", "isvirtual", "portfolio",
            "series", "wikidataid"]


def cr_numbers(text):
    """Catalogue numbers in a citation: 'no. 32.1.' / 'nos. 51.57, 51.58, and 51.59.'"""
    m = re.search(r"\bnos?\.\s*(.*?)\s+https?://", text) or re.search(r"\bnos?\.\s*(.*)$", text)
    if not m:
        return []
    return re.findall(r"(?<![\d.])(\d+(?:\.\d+)+)", m.group(1).replace(" and ", ", "))


def impression_type(title):
    m = re.search(r"\[([^\]]+)\]\s*$", title or "")
    return m.group(1) if m else None


def clean(v):
    if hasattr(v, "item"):  # numpy scalar -> python
        v = v.item()
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data_dir", help="the opendata repo's data/ folder")
    ap.add_argument("-o", "--out", default="data/nga/objects.json")
    a = ap.parse_args()
    d = Path(a.data_dir)

    text = pd.read_csv(d / "objects_text_entries.csv", low_memory=False)
    cites = text[text.text.fillna("").str.contains(CR_CITATION, regex=False)]
    cr = {}
    for oid, t in zip(cites.objectid, cites.text):
        cr.setdefault(int(oid), {"nums": [], "raw": []})
        nums = cr_numbers(t)
        cr[oid]["nums"] += [n for n in nums if n not in cr[oid]["nums"]]
        if not nums:
            cr[oid]["raw"].append(t)

    oc = pd.read_csv(d / "objects_constituents.csv", low_memory=False)
    roles = oc[oc.constituentid == GEMINI_CONSTITUENT].groupby("objectid").role.apply(
        lambda s: sorted(set(s.dropna())))

    objs = pd.read_csv(d / "objects.csv", low_memory=False, usecols=OBJ_COLS)
    keep = (objs.objectid.isin(cr) | objs.objectid.isin(roles.index)
            | objs.creditline.fillna("").str.contains("Gemini G.E.L", regex=False))
    objs = objs[keep]

    imgs = pd.read_csv(d / "published_images.csv", low_memory=False,
                       usecols=["depictstmsobjectid", "iiifurl", "iiifthumburl", "viewtype",
                                "sequence", "width", "height", "maxpixels", "openaccess",
                                "assistivetext"])
    imgs = imgs[imgs.depictstmsobjectid.isin(objs.objectid)].copy()
    imgs["view_rank"] = imgs.viewtype.map({"primary": 0}).fillna(1)
    imgs["seq"] = pd.to_numeric(imgs.sequence, errors="coerce").fillna(0)
    imgs = imgs.sort_values(["depictstmsobjectid", "view_rank", "seq"])
    first_img = imgs.groupby("depictstmsobjectid").head(1).set_index("depictstmsobjectid")

    out = []
    for r in objs.sort_values("objectid").itertuples(index=False):
        rec = {k: clean(getattr(r, k)) for k in OBJ_COLS}
        oid = rec["objectid"]
        rec["cr_numbers"] = cr.get(oid, {}).get("nums", [])
        if cr.get(oid, {}).get("raw"):
            rec["cr_citation_unparsed"] = cr[oid]["raw"]
        rec["gemini_roles"] = list(roles.get(oid, []))
        rec["impression_type"] = impression_type(rec["title"])
        rec["nga_url"] = OBJ_URL.format(oid)
        if oid in first_img.index:
            i = first_img.loc[oid]
            rec["image"] = {"iiif": i.iiifurl, "thumb": i.iiifthumburl,
                            "width": clean(i.width), "height": clean(i.height),
                            "maxpixels": clean(i.maxpixels), "open_access": bool(i.openaccess),
                            "alt": clean(i.assistivetext)}
        out.append(rec)

    path = Path(a.out)
    old = {o["objectid"]: o for o in json.loads(path.read_text())} if path.exists() else {}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                    encoding="utf-8")
    new = {o["objectid"]: o for o in out}
    added = new.keys() - old.keys()
    removed = old.keys() - new.keys()
    changed = [k for k in new.keys() & old.keys() if new[k] != old[k]]
    print(f"{len(out)} Gemini objects ({sum(1 for o in out if o['cr_numbers'])} with catalogue numbers) "
          f"-> {path}; added {len(added)}, removed {len(removed)}, changed {len(changed)}")
    summary = Path("reports/nga_sync_summary.md")
    summary.parent.mkdir(exist_ok=True)
    summary.write_text(
        f"# NGA open data sync\n\n- objects: {len(out)}\n- added: {len(added)}\n"
        f"- removed: {len(removed)}\n- changed: {len(changed)}\n\n"
        + "".join(f"- added {new[k]['accessionnum']} {new[k]['title']}\n" for k in sorted(added)[:200])
        + "".join(f"- removed {old[k]['accessionnum']} {old[k]['title']}\n" for k in sorted(removed)[:200]),
        encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
