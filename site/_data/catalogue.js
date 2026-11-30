// Loads the curated records (data/works/*.yaml) and NGA open data (data/nga/objects.json)
// and merges them into the structures the templates use. Nothing here writes to data/.
import fs from "node:fs";
import path from "node:path";
import yaml from "js-yaml";
import MarkdownIt from "markdown-it";
import config from "./config.js";

const ROOT = process.cwd();
const md = new MarkdownIt({ html: true, linkify: false, typographer: true });

const readYamlDir = (dir) =>
  fs.existsSync(dir)
    ? fs.readdirSync(dir).filter((f) => f.endsWith(".yaml")).sort()
        .map((f) => ({ ...yaml.load(fs.readFileSync(path.join(dir, f), "utf8")), _file: path.relative(ROOT, path.join(dir, f)) }))
    : [];

const catSort = (a, b) => {
  const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number);
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    if ((x[i] ?? -1) !== (y[i] ?? -1)) return (x[i] ?? -1) - (y[i] ?? -1);
  }
  return 0;
};
const slugify = (s) => String(s).toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "")
  .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");

function linkNga(rec, byCr, byAcc) {
  const seen = new Set(), objs = [];
  const add = (o) => { if (o && !seen.has(o.objectid)) { seen.add(o.objectid); objs.push(o); } };
  (rec.nga_accession || []).forEach((a) => add(byAcc.get(a)));
  if (rec.catnum) (byCr.get(rec.catnum) || []).forEach(add);
  const impressions = objs.filter((o) => !o.impression_type);
  const proofs = objs.filter((o) => o.impression_type);
  const primary = objs.find((o) => (rec.nga_accession || []).includes(o.accessionnum))
    || impressions[0] || objs[0] || null;
  return { objects: objs, impressions, proofs, primary };
}

export default function () {
  const nga = JSON.parse(fs.readFileSync(path.join(ROOT, "data/nga/objects.json"), "utf8"));
  const byCr = new Map(), byAcc = new Map();
  for (const o of nga) {
    byAcc.set(o.accessionnum, o);
    for (const n of o.cr_numbers) byCr.set(n, [...(byCr.get(n) || []), o]);
  }

  const drafts = (r) => String(r.status || "").startsWith("draft");
  let works = readYamlDir(path.join(ROOT, "data/works"))
    .filter((r) => config.showDrafts || !drafts(r))
    .map((r) => {
      const nga = linkNga(r, byCr, byAcc);
      const p = nga.primary;
      return {
        ...r,
        isDraft: drafts(r),
        url: `/works/${r.catnum}/`,
        year: r.dates?.publication || (p?.beginyear ? String(p.beginyear) : null),
        nga,
        // Fallbacks from the NGA record when the archived Gemini data has not been imported yet
        display: {
          specifications: r.specifications || p?.medium || null,
          dimensions: r.dimensions || p?.dimensions || null,
          fromNga: !r.specifications && !!p,
        },
        image: p?.image || nga.impressions.find((o) => o.image)?.image || nga.objects.find((o) => o.image)?.image || null,
        imageObject: [p, ...nga.impressions, ...nga.objects].find((o) => o?.image) || null,
      };
    })
    .sort((a, b) => catSort(a.catnum, b.catnum));

  works.forEach((w, i) => { w.prev = works[i - 1]?.catnum || null; w.next = works[i + 1]?.catnum || null; });

  // Artists, keyed by catalogue artist number
  const artistMap = new Map();
  for (const w of works) {
    const a = artistMap.get(w.artist_no) || { no: w.artist_no, names: {}, works: [] };
    a.names[w.artist] = (a.names[w.artist] || 0) + 1;
    a.works.push(w);
    artistMap.set(w.artist_no, a);
  }
  const artists = [...artistMap.values()].map((a) => {
    const name = Object.keys(a.names).sort((x, y) => x.length - y.length)[0];
    const years = a.works.map((w) => w.year).filter(Boolean).sort();
    return { ...a, name, slug: slugify(name), url: `/artists/${slugify(name)}/`,
             sortName: name.split(" ").slice(-1)[0] + " " + name,
             years: years.length ? `${years[0]}–${years[years.length - 1]}` : "" };
  }).sort((x, y) => x.sortName.localeCompare(y.sortName));
  const artistByNo = new Map(artists.map((a) => [a.no, a]));
  works.forEach((w) => { w.artistUrl = artistByNo.get(w.artist_no)?.url; });

  // Chronology
  const yearMap = new Map();
  for (const w of works) yearMap.set(w.year || "undated", [...(yearMap.get(w.year || "undated") || []), w]);
  const years = [...yearMap.entries()].sort().map(([year, ws]) => ({ year, works: ws }));

  // Candidate additions (not yet catalogued)
  const candidates = config.showCandidates
    ? readYamlDir(path.join(ROOT, "data/works/candidates")).map((r) => {
        const n = linkNga(r, byCr, byAcc);
        const io = [n.primary, ...n.objects].find((o) => o?.image) || null;
        return { ...r, nga: n, image: io?.image || null, imageObject: io,
                 id: `nga-${slugify(r.nga_accession?.[0] || r._file)}`,
                 url: `/additions/nga-${slugify(r.nga_accession?.[0] || r._file)}/` };
      }).sort((a, b) => (a.dates?.publication || "").localeCompare(b.dates?.publication || "") || a.artist.localeCompare(b.artist))
    : [];

  // Essays, guide, glossary, credits (imported from the archive, Markdown with front matter)
  const textDir = path.join(ROOT, "data/content");
  const texts = fs.existsSync(textDir)
    ? fs.readdirSync(textDir).filter((f) => f.endsWith(".md")).sort().map((f) => {
        const raw = fs.readFileSync(path.join(textDir, f), "utf8");
        const m = raw.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
        const front = m ? yaml.load(m[1]) : {};
        const slug = f.replace(/\.md$/, "");
        return { slug, url: `/texts/${slug}/`, ...front, html: md.render(m ? m[2] : raw) };
      })
    : [];

  const stats = {
    works: works.length,
    artists: artists.length,
    withNga: works.filter((w) => w.nga.objects.length).length,
    ngaObjects: nga.length,
    drafts: works.filter((w) => w.isDraft).length,
    reviewed: works.filter((w) => !w.isDraft).length,
    candidates: candidates.length,
    firstYear: years[0]?.year,
    lastYear: years.filter((y) => y.year !== "undated").slice(-1)[0]?.year,
  };

  return { works, artists, years, candidates, texts, stats };
}
