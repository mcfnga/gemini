"""Extract the catalogue checklist from NGA's April 2025 archive index PDF.

Output: data/source/pdf_index.csv with one row per catalogue entry:
    position      0-based order in the archived site's catalogue-number sort (sort=2)
    catnum        catalogue number, e.g. 1.1 or 26.58.1
    artist_no     leading number of catnum (the catalogue's artist number)
    artist        artist heading the entry sits under in the PDF
    title         title as printed in the PDF
    pub_year      "published YYYY" year
    index_page    archived index page number ("Page N") the entry appears on
    archive_record_url  Archive-It URL for the record page (view=record&skip=position)

The PDF's own links point to the archived index pages (30 records each). The
record URL is derived from position; verify with `fetch_archive.py --check`.
"""
import argparse
import csv
import re
from pathlib import Path

import pypdf

COLLECTION = "22902"
RECORD_URL = ("https://wayback.archive-it.org/{c}/2024/https://www.nga.gov/fcgi-bin/"
              "gemini.pl?view=record&limit=30&sort=2&skip={skip}")

ENTRY = re.compile(r"^(\d+(?:\.\d+)+)\s+(.*)$")
PUBLISHED = re.compile(r",?\s*published\s+(\d{4})\s*$")
PAGE = re.compile(r"^Page\s+(\d+)\s*$")
FOOTER = re.compile(r"^April 2025 National Gallery of Art Archives\s+\d+\s*$")
SKIP_LINES = {"Gemini G.E.L. site index for object pages"}


def extract(pdf_path):
    reader = pypdf.PdfReader(pdf_path)
    rows, artist, index_page, pending = [], None, None, None

    def flush():
        nonlocal pending
        if pending is None:
            return
        text = re.sub(r"\s+", " ", pending["raw"]).strip()
        m = PUBLISHED.search(text)
        pending["pub_year"] = m.group(1) if m else ""
        pending["title"] = PUBLISHED.sub("", text).strip() if m else text
        if not m:
            pending["note"] = "no 'published YYYY' found"
        del pending["raw"]
        rows.append(pending)
        pending = None

    for pno, page in enumerate(reader.pages):
        if pno == 0:  # introduction page
            continue
        for line in (page.extract_text() or "").splitlines():
            line = line.strip()
            if not line or FOOTER.match(line) or line in SKIP_LINES:
                continue
            m = PAGE.match(line)
            if m:
                flush()
                index_page = int(m.group(1))
                continue
            m = ENTRY.match(line)
            if m:
                flush()
                catnum = m.group(1)
                pending = {"catnum": catnum, "artist_no": catnum.split(".")[0],
                           "artist": artist, "index_page": index_page,
                           "pdf_page": pno + 1, "raw": m.group(2), "note": ""}
                continue
            if pending is not None and not PUBLISHED.search(pending["raw"]):
                pending["raw"] += " " + line  # wrapped title
                continue
            flush()
            artist = line  # artist heading
    flush()

    for i, r in enumerate(rows):
        r["position"] = i
        r["archive_record_url"] = RECORD_URL.format(c=COLLECTION, skip=i)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf", nargs="?", default="data/source/geminigel_index_2025-04.pdf")
    ap.add_argument("-o", "--out", default="data/source/pdf_index.csv")
    a = ap.parse_args()
    rows = extract(a.pdf)
    cols = ["position", "catnum", "artist_no", "artist", "title", "pub_year",
            "index_page", "pdf_page", "archive_record_url", "note"]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    dupes = len(rows) - len({r["catnum"] for r in rows})
    print(f"{len(rows)} entries, {len({r['artist'] for r in rows})} artist headings, "
          f"{dupes} duplicate catalogue numbers -> {a.out}")


if __name__ == "__main__":
    main()
