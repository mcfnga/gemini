"""Parse the raw archive cache into structured data.

    python pipeline/parse_archive.py

Reads  cache/archive/records/*.html  -> data/source/archive_records.json
       cache/archive/static/*.htm    -> data/content/<name>.md   (review before publishing)

Record pages store each field as <tr><td width="110">Label</td><td>Value</td></tr>.
Labels seen in the archive (2024 capture): Catalogue Number, Artist, Series, Title,
Start Date, Signature Date, Publication Date, Gemini Work Number, Gemini Publication
Sequence Number, NGA Accession Number, Specifications, Colors or Sequence,
Dimensions, Notes on Dimensions, Weight, Support, Edition, Collaboration and
Supervision, Experimentation and Development, Processing and Proofing, Edition
Printing, Edition Production, Notes on Dates, Fabrication Notes, Remarks.
Unknown labels are kept, never dropped.
"""
import argparse
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup
from markdownify import markdownify

KNOWN = {
    "Catalogue Number": "catnum", "Artist": "artist", "Series": "series", "Title": "title",
    "Start Date": "start_date", "Signature Date": "signature_date",
    "Publication Date": "publication_date", "Gemini Work Number": "gemini_work_number",
    "Gemini Publication Sequence Number": "gemini_sequence_number",
    "NGA Accession Number": "nga_accession", "Specifications": "specifications",
    "Colors or Sequence": "colors_or_sequence", "Dimensions": "dimensions",
    "Support": "support", "Edition": "edition",
    "Collaboration and Supervision": "collaboration_supervision",
    "Processing and Proofing": "processing_proofing", "Edition Printing": "edition_printing",
    "Experimentation and Development": "experimentation_and_development",
    "Edition Production": "edition_production", "Notes on Dates": "notes_on_dates",
    "Notes on Dimensions": "notes_on_dimensions", "Weight": "weight",
    "Fabrication Notes": "fabrication_notes", "Remarks": "remarks",
}
GLOSSARY_LINK = re.compile(r"\s*\(\s*glossary of impressions\s*\)\s*$", re.I)
NAV = {"overview", "search", "guide", "essay", "glossary", "credits", "home", "nga home",
       "back to list", "next item on list", "previous item on list", "top"}


def slug(label):
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


def clean(text):
    text = re.sub(r"\s+", " ", text).strip()
    return GLOSSARY_LINK.sub("", text)


def parse_record(html, position):
    soup = BeautifulSoup(html, "lxml")
    rec = {"position": position, "fields": {}, "extra_fields": {}}
    for tr in soup.find_all("tr"):
        cells = tr.find_all("td", recursive=False)
        if len(cells) == 2 and cells[0].get("width") == "110":
            label = clean(cells[0].get_text(" "))
            value = clean(cells[1].get_text(" "))
            if label in KNOWN:
                rec["fields"][KNOWN[label]] = value
            elif label:
                rec["extra_fields"][slug(label)] = value
    text = soup.get_text("\n")
    m = re.search(r"^\s*(©.*)$", text, re.M)
    rec["copyright_line"] = clean(m.group(1)) if m else ""
    imgs = []
    for img in soup.find_all("img"):
        src = img.get("src") or ""
        m = re.search(r"media\.nga\.gov/gemini/size\d/(d\d+/\d+\.jpg)", src)
        if m and m.group(1) not in imgs:
            imgs.append(m.group(1))
    rec["images"] = imgs  # path under media.nga.gov/gemini/sizeN/
    nums = {int(n) for n in re.findall(r"imgnum=(\d+)", html)}
    rec["image_count"] = max(nums) if nums else len(imgs)
    return rec


def rewrite_link(href):
    if not href:
        return href
    href = re.sub(r"^https?://wayback\.archive-it\.org/\d+/\d+[a-z_]*/", "", href)
    m = re.search(r"gemini\.pl\?.*\bcatnum=([\d.]+)", href)
    if m:
        return f"/works/{m.group(1)}/"
    m = re.search(r"(?:^|/gemini/)([\w.]+)\.htm(#.*)?$", href)
    if m:
        return f"/texts/{m.group(1)}/" + (m.group(2) or "")
    return href


def tidy_markdown(md):
    """Replace the old site's image furniture with text; photos become captioned placeholders
    until their files (cache/archive/static/images) are added with rights clearance."""
    md = re.sub(r"!\[[^\]]*\]\((?:[^)]*/)?(?:title|titles|record)\.gif\)\s*", "", md)
    md = re.sub(r"!\[previous\]\((?:[^)]*/)?prev\.gif\)", "← previous", md)
    md = re.sub(r"!\[next\]\((?:[^)]*/)?next\.gif\)", "next →", md)
    md = re.sub(r"!\[([^\]]+)\]\((?:[^)]*/)?quote\.gif\)", lambda m: "\n> " + m.group(1).strip() + "\n", md)

    def photo(m):
        alt = re.sub(r"\s+", " ", m.group(1)).strip()
        return f'<span class="photo-pending" data-src="{m.group(2)}">Photograph: {alt}</span>'
    md = re.sub(r"!\[([^\]]*)\]\(((?:[^)]*/)?images/[^)\s]+)\)", photo, md)
    md = re.sub(r"!\[([^\]]*)\]\(((?!https?:)[^)\s]+\.(?:jpe?g|gif|png))\)", photo, md)
    return re.sub(r"\n{3,}", "\n\n", md)


def strip_repeated_heading(md, title):
    """Drop the old page header that repeats the page title: a first line with the section
    name ("Essay", "Guide" ...), the essays' bold "Gemini G.E.L.: A Catalogue Raisonné, ..."
    block, and a title graphic left as a photo placeholder."""
    section = title.split(":")[0].strip().lower()
    lines = md.lstrip("\n").split("\n")
    if lines and lines[0].strip().lower() in {section, title.strip().lower()}:
        lines = lines[1:]
    md = "\n".join(lines).lstrip("\n")
    md = re.sub(r"^\*\*Gemini G\.E\.L\.: A Catalogue Raisonn[ée][^*]*\*\*\s*", "", md)
    md = re.sub(r'^<span class="photo-pending"[^>]*>Photograph: ' + re.escape(title) + r"</span>\s*", "",
                md, flags=re.I)
    return md


def parse_static(html, name):
    soup = BeautifulSoup(html, "lxml")
    title = soup.title.get_text(strip=True) if soup.title else name
    title = re.sub(r"^NGA \| Gemini G\.E\.L\.\s*-?\s*", "", title) or name
    body = soup.body or soup
    for t in body.find_all(["script", "style", "noscript", "map"]):
        t.decompose()
    for a in body.find_all("a"):
        if a.get_text(" ", strip=True).lower() in NAV:
            a.decompose()
        else:
            a["href"] = rewrite_link(a.get("href"))
    for img in body.find_all("img"):
        if "/gemini/images/" in (img.get("src") or "") and img.get("alt", "").startswith("Gemini G.E.L."):
            img.decompose()  # title banner
    # The old site used tables for layout; unwrap them so headings and paragraphs survive.
    for t in body.find_all(["table", "thead", "tbody", "tr", "center", "font"]):
        t.unwrap()
    for td in body.find_all(["td", "th"]):
        td.name = "div"
    for s in body.find_all(string=True):
        if re.fullmatch(r"[\s|]*", s) and "|" in s:
            s.replace_with(" ")
    md = markdownify(str(body), heading_style="ATX")
    md = re.sub(r"Copyright ©.*National Gallery of Art.*", "", md)
    md = re.sub(r"^[\s|]+$", "", md, flags=re.M)
    md = strip_repeated_heading(tidy_markdown(re.sub(r"\n{3,}", "\n\n", md)), title).strip()
    front = (f"---\ntitle: {json.dumps(title)}\nsource: https://www.nga.gov/gemini/{name}.htm\n"
             f"status: needs-review\n---\n\n")
    return front + md + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default="cache/archive")
    ap.add_argument("--out", default="data/source/archive_records.json")
    ap.add_argument("--content", default="data/content")
    a = ap.parse_args()
    cache = Path(a.cache)

    recs = [parse_record(p.read_text("utf-8", "replace"), int(p.stem))
            for p in sorted((cache / "records").glob("*.html"))]
    Path(a.out).write_text(json.dumps(recs, indent=1, ensure_ascii=False), encoding="utf-8")
    extra = sorted({k for r in recs for k in r["extra_fields"]})
    print(f"{len(recs)} records -> {a.out}" + (f"; unrecognised labels: {extra}" if extra else ""))

    out = Path(a.content)
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in sorted((cache / "static").glob("*.htm*")):
        target = out / f"{p.stem}.md"
        if target.exists() and "status: needs-review" not in target.read_text("utf-8")[:400]:
            continue  # an editor has already reviewed this text; never overwrite it
        target.write_text(parse_static(p.read_text("utf-8", "replace"), p.stem), encoding="utf-8")
        n += 1
    print(f"{n} static pages -> {out}/ (status: needs-review)")


if __name__ == "__main__":
    main()
