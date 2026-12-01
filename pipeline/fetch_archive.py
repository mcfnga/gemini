"""Download the archived Gemini G.E.L. catalogue from Archive-It (collection 22902).

Run this on a machine that can reach wayback.archive-it.org. It is polite
(one request at a time, 4 s between requests, waits out rate limits)
and resumable: files already in the cache are skipped, so you can stop and
restart at any point.

    python pipeline/fetch_archive.py records          # 2,325 catalogue records
    python pipeline/fetch_archive.py static           # essays, guide, glossary, credits, notes
    python pipeline/fetch_archive.py images --size 3  # OPTIONAL, see note below
    python pipeline/fetch_archive.py check            # compare fetched records to the PDF index

Raw HTML lands in cache/archive/ (git-ignored). Then run parse_archive.py.

Pages are requested in Archive-It's raw "id_" mode, which returns the page as
originally captured, without the replay toolbar or rewritten links.

Images: the works are in copyright (artists / ARS / Gemini G.E.L.). Images are
downloaded only for internal review and are git-ignored; do not publish them
without clearance.
"""
import argparse
import csv
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

try:  # trust the operating system's certificates (e.g. NGA's network certificate on a Mac)
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

COLLECTION = "22902"
WAYBACK = f"https://wayback.archive-it.org/{COLLECTION}"
RAW = WAYBACK + "/2024id_/{url}"
CDX = WAYBACK + "/timemap/cdx"
RECORD = "https://www.nga.gov/fcgi-bin/gemini.pl?view=record&limit=30&sort=2&skip={skip}"
CACHE = Path("cache/archive")
UA = "NGA-GeminiCR-recovery/0.1 (catalogue raisonne recovery; contact: set GEMINI_CONTACT)"


class Fetcher:
    def __init__(self, delay, contact):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA.replace("set GEMINI_CONTACT", contact or "unset")
        self.delay = delay

    def get(self, url, binary=False, tries=20):
        """Polite GET. Waits `delay` before every request; on a rate limit or server
        error it honours Retry-After, else backs off (up to 15 min) and keeps trying.
        Returns None after `tries` failures so the caller can log it and move on."""
        wait = self.delay
        for attempt in range(tries):
            time.sleep(wait)
            try:
                r = self.s.get(url, timeout=60)
            except requests.RequestException as e:
                print(f"  network error ({e}); retrying", file=sys.stderr)
                wait = min(wait * 2 + 5, 300)
                continue
            limited = r.status_code == 429 or (
                not binary and "Rate limit reached" in r.text[:2000])
            if limited or r.status_code >= 500:
                retry_after = r.headers.get("Retry-After", "")
                wait = (int(retry_after) + 5 if retry_after.isdigit()
                        else min(wait * 2 + 30, 900))
                print(f"  {time.strftime('%H:%M')} rate limited / HTTP {r.status_code}; "
                      f"waiting {wait:.0f}s (attempt {attempt + 1}/{tries})", file=sys.stderr)
                continue
            return r
        print(f"  gave up on {url} for now; rerun later to retry it", file=sys.stderr)
        return None


def cdx(f, prefix):
    r = f.get(f"{CDX}?url={prefix}&matchType=prefix&filter=statuscode:200&collapse=urlkey")
    if r is None:
        sys.exit("Archive-It index unavailable (rate limited); try again later.")
    return [line.split(" ")[2] for line in r.text.strip().splitlines() if line.strip()]


def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(content)
    tmp.replace(path)


def cmd_records(f, a):
    rows = list(csv.DictReader(open(a.index, encoding="utf-8")))
    todo = [r for r in rows if not (CACHE / "records" / f"{int(r['position']):04d}.html").exists()]
    print(f"{len(rows) - len(todo)} cached, {len(todo)} to fetch")
    for n, r in enumerate(todo, 1):
        pos = int(r["position"])
        resp = f.get(RAW.format(url=RECORD.format(skip=pos)))
        if resp is None:
            continue  # rate limited for too long; picked up on the next run
        if resp.status_code != 200 or "Catalogue Number" not in resp.text:
            print(f"  [{pos}] {r['catnum']}: HTTP {resp.status_code}, no record found", file=sys.stderr)
            (CACHE / "missing.txt").open("a").write(f"{pos}\t{r['catnum']}\t{resp.status_code}\n")
            continue
        save(CACHE / "records" / f"{pos:04d}.html", resp.content)
        if n % 50 == 0:
            print(f"  {n}/{len(todo)} (last: {r['catnum']})")


def cmd_static(f, a):
    urls = sorted({u for u in cdx(f, "https://www.nga.gov/gemini/")
                   if urlparse(u).path.endswith((".htm", ".html")) and "?" not in u})
    print(f"{len(urls)} static pages in the archive")
    for u in urls:
        out = CACHE / "static" / Path(urlparse(u).path).name
        if out.exists():
            continue
        r = f.get(RAW.format(url=u))
        if r is not None and r.status_code == 200:
            save(out, r.content)
        else:
            print(f"  {u}: {'gave up' if r is None else f'HTTP {r.status_code}'}", file=sys.stderr)
    # Site furniture referenced by the static pages (photos on the home page, essay figures)
    for u in sorted(set(cdx(f, "https://www.nga.gov/gemini/images/"))):
        out = CACHE / "static" / "images" / Path(urlparse(u).path).name
        if not out.exists() and "?" not in u:
            r = f.get(RAW.format(url=u), binary=True)
            if r is not None and r.status_code == 200:
                save(out, r.content)


def cmd_images(f, a):
    archived = set(cdx(f, f"https://media.nga.gov/gemini/size{a.size}/"))
    print(f"{len(archived)} size{a.size} images in the archive")
    for u in sorted(archived):
        out = Path("cache/images") / f"size{a.size}" / Path(urlparse(u).path).name
        if not out.exists():
            r = f.get(RAW.format(url=u), binary=True)
            if r is not None and r.status_code == 200:
                save(out, r.content)


def cmd_check(f, a):
    rows = list(csv.DictReader(open(a.index, encoding="utf-8")))
    bad = missing = 0
    for r in rows:
        p = CACHE / "records" / f"{int(r['position']):04d}.html"
        if not p.exists():
            missing += 1
            continue
        m = re.search(r"Catalogue Number</td>\s*<td[^>]*>\s*([\d.]+)", p.read_text("utf-8", "replace"))
        if not m or m.group(1) != r["catnum"]:
            bad += 1
            print(f"  position {r['position']}: PDF says {r['catnum']}, page says {m and m.group(1)}")
    print(f"{len(rows)} in index, {missing} not fetched, {bad} mismatched")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["records", "static", "images", "check"])
    ap.add_argument("--index", default="data/source/pdf_index.csv")
    ap.add_argument("--delay", type=float, default=4.0, help="seconds between requests (default 4)")
    ap.add_argument("--size", default="3", choices=["1", "3", "6"], help="image size folder")
    ap.add_argument("--contact", default="", help="email to put in the User-Agent")
    a = ap.parse_args()
    f = Fetcher(a.delay, a.contact)
    {"records": cmd_records, "static": cmd_static, "images": cmd_images, "check": cmd_check}[a.command](f, a)


if __name__ == "__main__":
    main()
