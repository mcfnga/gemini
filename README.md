# Gemini G.E.L. Catalogue Raisonné — experimental edition

A rebuild of the National Gallery of Art's Gemini G.E.L. Online Catalogue Raisonné
(nga.gov/gemini, 2001–2024) as a static site that lives in git and can be updated over time.

Live site: https://mcfnga.github.io/gemini/ · Design, security, maintenance and how to copy it
for another catalogue: [ARCHITECTURE.md](ARCHITECTURE.md)

- **Stable:** plain data files plus a static site, with no database or server-side search to fail.
  Every entry has a permanent address, `/works/<catalogue number>/`.
- **Updatable:** curators and developers edit YAML files through pull requests. Every change is
  reviewed, validated and kept in the history.
- **Connected:** NGA collection data (accession numbers, proofs, credit lines) syncs weekly from
  [NationalGalleryOfArt/opendata](https://github.com/NationalGalleryOfArt/opendata) (CC0).

## Where the data comes from

| Source | What it gives | How it gets here |
|---|---|---|
| `data/source/geminigel_index_2025-04.pdf` (NGA Archives, April 2025) | Checklist: 2,325 catalogue numbers, titles, artists, publication years, in original order | `extract_pdf_index.py` → `data/source/pdf_index.csv` (done) |
| Archived site, Archive-It collection 22902 (captured July–Dec 2024) | Full Gemini documentation for each edition, plus the essays, guide, glossaries and credits | `fetch_archive.py` + `parse_archive.py` (**run locally, see below**) |
| NGA open data | Accession numbers, proofs and impressions, credit lines, NGA object pages, image references | `sync_nga.py` → `data/nga/objects.json` (weekly) |

## Repository layout

```
data/
  works/<catnum>.yaml        ← THE CATALOGUE. One editable file per entry.
  works/candidates/*.yaml    ← later Gemini editions found in NGA data, awaiting a curator
  content/*.md               ← essays, guide, glossary, credits (after archive import)
  redirects.yaml             ← old addresses that moved (e.g. glossary2 → glossary/#d)
  nga/objects.json           ← generated weekly; do not edit
  source/                    ← PDF, crosswalk CSV, parsed archive data (provenance)
pipeline/                    ← Python import, sync, QA and validation scripts
site/                        ← Eleventy templates, data loader, CSS
reports/qa.md                ← gaps and conflicts to resolve
reports/url_map.csv          ← old catalogue URLs → new paths (for redirects)
.github/workflows/           ← check (PRs), deploy (main → GitHub Pages), sync-nga (weekly)
```

## Status workflow for an entry

`draft-pdf` → `draft-archive` → `as-published` → `reviewed` (or `withdrawn`)

- `draft-pdf`: checklist fields only. Specifications and dimensions show NGA's values, marked **NGA**.
- `draft-archive`: imported from the archive, not yet accepted.
- `as-published`: the text of the original online catalogue, unchanged. All 2,325 original
  entries were set to this on 1 Dec 2026. Shows a source line, no draft note.
- `reviewed`: checked or corrected by a curator since. Use this whenever you change an entry's content.
- `published` is accepted as a synonym of `reviewed`. **Scripts never overwrite any of these files.**

Entries whose accession numbers disagree with NGA's collection data, or share an accession number
with another entry, show an "Under review" note. The note is worked out at every build, so it
disappears by itself once the data is corrected.

Re-running any pipeline step is safe. `seed_works.py` only creates missing files, and only upgrades
files still at `draft-pdf`.

## One-time step: recover the archived records

Archive-It is reachable from a normal network. The script makes one request every four seconds and
waits out rate limits, so 2,325 records take roughly 3 hours; the static pages take a few minutes.
If it stops, run the same command again: it skips what is already downloaded.

```bash
python3 -m venv .venv && source .venv/bin/activate   # Python 3.12+; .python-version says 3.13
pip install -r pipeline/requirements.txt
# Behind a network that inspects HTTPS (pip fails with CERTIFICATE_VERIFY_FAILED), first run:
#   security find-certificate -a -p /Library/Keychains/System.keychain \
#     /System/Library/Keychains/SystemRootCertificates.keychain > ~/mac-ca-bundle.pem
#   export PIP_CERT=~/mac-ca-bundle.pem
# The scripts themselves use the system's certificates automatically (truststore).
python pipeline/fetch_archive.py records --contact you@nga.gov   # resumable; Ctrl-C and rerun any time
python pipeline/fetch_archive.py static
python pipeline/fetch_archive.py check       # every page's catalogue number vs the PDF
python pipeline/parse_archive.py             # -> data/source/archive_records.json, data/content/*.md
python pipeline/seed_works.py                # upgrades draft-pdf entries to draft-archive
python pipeline/qa_report.py
git checkout -b import/archive && git add data reports && git commit -m "Import archived catalogue records"
```

Optional: `fetch_archive.py images --size 3` downloads the archived images (about 2,140 per size)
into `cache/images/` for internal review. They are git-ignored on purpose; see Images below.

## Everyday editing

1. Create a branch, then edit `data/works/<catnum>.yaml` (or a text in `data/content/`).
2. Set `status: reviewed` when the entry has been checked.
3. Open a pull request. The **Check** workflow validates the records, runs the tests and builds the site.
4. Merge. **Deploy** publishes to GitHub Pages.

**Adding a later edition:** pick a file in `data/works/candidates/`, give it a catalogue number,
rename it to `<catnum>.yaml`, move it to `data/works/`, add `artist_no` and `sort`, and set its status.
Editions that are not in NGA's collection can be added the same way by writing a new file.

## Run locally

```bash
npm install
npm run build          # Eleventy + Pagefind search index -> _site/
npx http-server _site  # or any static server
```

## Settings (`site/_data/config.js`)

- `images`: `"nga-iiif"` (default) shows NGA's IIIF images, never larger than `imageMaxPixels` (900)
  or NGA's own `maxpixels` for the image. Gemini G.E.L. and NGA approved this use at 900 pixels
  (30 Nov 2026). `"none"` hides images. Can also be set per deploy with the repository variable `SITE_IMAGES`.
- `showCandidates`, `showDrafts`: hide work-in-progress before a public launch.

## Moving to nga.gov later

The output in `_site/` is plain HTML, CSS, JSON and a client-side search index. It can be hosted
anywhere, including under nga.gov. Build with `PATH_PREFIX=/gemini/` to serve it from that path, and
use `reports/url_map.csv` to set up redirects from the old catalogue URLs.
