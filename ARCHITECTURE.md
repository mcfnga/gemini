# Architecture

How the Gemini G.E.L. Catalogue Raisonné site is built, why, what it costs to keep running, and how to
stand up the same kind of site for another catalogue.

## Goals

1. **Minimal maintenance.** Nothing to patch on a server; the site keeps working if nobody touches it.
2. **Small attack surface.** Visitors download plain files. No logins, forms, cookies, analytics,
   databases or server code.
3. **Easy to replicate.** One repository holds data, code and publishing; a copy is a fork plus a
   settings file.
4. **Durable and citable.** Every entry has a permanent address, and every change is in git history.

## The shape of it

```
 sources (one-off import)          repository (the master copy)              published (GitHub Pages)
 ───────────────────────           ────────────────────────────              ────────────────────────
 PDF index ──┐                     data/works/<catnum>.yaml  ◄── people edit  _site/  plain HTML, CSS,
 Archive-It ─┼─► pipeline/*.py ──► data/content/*.md            via PRs        JSON, search index
 NGA open data ─(weekly)─────────► data/nga/objects.json                       ▲
                                   site/ templates + config ──► Eleventy ──────┘ + Pagefind (build time)
```

- **Data is files.** Each catalogue entry is one YAML file; texts are Markdown; NGA's collection data is
  one generated JSON file. Edits are pull requests, so every change is reviewed, validated and kept.
- **The site is generated, not served.** Eleventy turns the files into about 2,500 static pages in under
  10 seconds; Pagefind builds a search index that runs in the visitor's browser. No search server.
- **GitHub Actions does all the work.** Pull requests are checked, `main` is deployed, NGA data is synced
  weekly. Nobody needs Node or Python installed to edit an entry.

## What a visitor's browser loads

| From | What |
|---|---|
| `mcfnga.github.io/gemini/` | HTML, CSS, one small search script, the Pagefind search files, logo |
| `api.nga.gov` | Artwork images (IIIF, 900 px maximum, with Gemini G.E.L. and NGA permission) |

Nothing else: no fonts, trackers or third-party scripts. A Content-Security-Policy in every page
enforces this, so even if unexpected markup got into the data, the browser would refuse to run it.

## Security model

| Risk | Mitigation |
|---|---|
| Malicious markup in catalogue text | `validate.py` rejects scripts, frames, forms and event handlers in any record or text; the CSP blocks inline and third-party scripts regardless |
| Compromised GitHub Action | Every action is pinned to a full commit SHA and comes from GitHub (`actions/*`); the old third-party PR action was replaced by GitHub's own CLI |
| Compromised npm or Python package | Exact versions are locked (`package-lock.json`, `pipeline/requirements.txt`); `npm ci --ignore-scripts` stops install scripts from running; Dependabot proposes vetted updates monthly |
| Over-powered workflow tokens | Read-only by default; only the deploy job can publish Pages, only the sync job can push a branch; checkouts don't keep credentials |
| Unreviewed changes going live | Recommended branch protection: `main` changes only via a pull request that passes **Check** (see below) |
| Visitor privacy | No cookies, analytics or forms; GitHub Pages serves over HTTPS |
| Premature discovery | Every page carries `<meta name="robots" content="noindex, nofollow">` while the edition is experimental (`robots` in `site/_data/config.js`) |

### One-time repository settings (Settings in GitHub, admin only)

- **Branches → add a rule for `main`:** require a pull request, and require the **Check** status to pass.
- **Actions → General:** allow only actions created by GitHub; set default workflow permissions to
  *read*; tick **Allow GitHub Actions to create and approve pull requests** (needed by the weekly sync).
- **Code security:** turn on Dependabot alerts and security updates, and secret scanning.
- **Pages:** source = GitHub Actions; enforce HTTPS.

## Maintenance: what needs a person, and how often

| When | What | Effort |
|---|---|---|
| Weekly, if NGA data changed | Merge the "NGA open data sync" pull request (or leave it; the site works either way) | minutes |
| Monthly | Merge Dependabot's grouped update PRs once **Check** passes | minutes |
| Every ~2 months of no commits | GitHub disables scheduled workflows in a public repository after 60 days without activity; re-enable the sync under Actions, or merging any PR keeps it alive | 1 click |
| As needed | Curators edit entries; set `status: reviewed` on anything changed | ongoing |

If nobody does any of this, the published site keeps working. It just stops picking up NGA changes.

### Dependencies that could change underneath the site

- **NGA's IIIF image service and `nga.gov/accession/<number>` links.** If either changes, images show
  their alt text and links break; the catalogue itself is unaffected. To switch images off, set the
  repository variable `SITE_IMAGES` to `none` and re-run **Deploy site**.
- **NGA open data format.** If NGA renames columns, the weekly sync fails visibly (a red run in Actions)
  and the site keeps its last good data.
- **Archive-It.** Only needed again to re-import; everything recovered is already in `data/`.

### Limits

GitHub's published limits: sites up to 1 GB, a soft bandwidth limit of 100 GB a month, deployments
time out after 10 minutes, and Pages is not meant for commercial or sensitive-data sites. This site is
about 66 MB built, with about 18 MB of data, and builds in about 10 seconds.

### When something breaks

- **A build fails:** the previous version stays live. Fix forward, or revert the commit.
- **Wrong content went live:** revert the commit on `main`; the site redeploys in about a minute.
- **Need an old version:** every deploy corresponds to a commit; check it out and `npm run build`.

## Decisions and trade-offs

- **Eleventy + Pagefind, not GitHub's built-in Jekyll.** Jekyll needs no Actions, but can't build a
  client-side search index or merge YAML and JSON data as easily; both tools here are mature, have few
  dependencies and produce plain files.
- **One YAML file per entry, not a spreadsheet or database.** Line-by-line history and review per entry,
  no merge conflicts between people editing different works, readable without tools.
- **Hot-linked IIIF images, not copies in the repo.** NGA stays the single source and the permission's
  size limit is enforced by NGA's server; the trade-off is a runtime dependency on `api.nga.gov`.
- **Flags computed at build time.** "Under review" notes come from comparing the catalogue with NGA's
  data at every build, so they disappear by themselves when either side is corrected.

## Replicating the site for another catalogue

The engine is generic; the catalogue is data plus a settings file.

1. **Copy the repository.** In GitHub: Settings → General → tick *Template repository* on this repo once;
   then *Use this template* to create the new one (or fork it).
2. **Edit `site/_data/config.js`.** Title, header text, banner, publisher, citation form, credit lines,
   image policy.
3. **Replace the look and words.** `site/assets/logo.png` and `site/favicon.ico`; the home page text in
   `site/index.njk` and the About page in `site/about.njk`; colours at the top of `site/assets/style.css`.
4. **Replace the data.** Put one YAML file per entry in `data/works/`, named by its catalogue number.
   Required: `catnum`, `status`, `artist_no`, `artist`, `title`; everything else is optional and shows
   only when present. Texts go in `data/content/*.md`. Run `python pipeline/validate.py`.
5. **Adapt the field labels** for that catalogue's fields in `site/works.njk` (the `<dl class="record">`
   block).
6. **NGA collection link (optional).** If the works are at NGA, keep `sync_nga.py` and change how it
   selects objects (the Gemini constituent number and bibliography citation at the top of the file). If
   not, delete `data/nga/` handling and the sync workflow.
7. **Publish.** Settings → Pages → Source: GitHub Actions, apply the one-time settings above, and push.

For a catalogue whose old site is in NGA's Archive-It collection, `pipeline/fetch_archive.py` and
`parse_archive.py` show the recovery approach: use the collection's capture index (CDX) to list
URLs, request pages in raw `id_` mode, parse the record tables, and keep the raw pages out of git.
