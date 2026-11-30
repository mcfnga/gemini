export const data = { permalink: "/data/later-editions.json", eleventyExcludeFromCollections: true };
export function render({ catalogue }) {
  return JSON.stringify(catalogue.candidates.map((c) => ({
    status: c.status, artist: c.artist, title: c.title, dates: c.dates, nga_accession: c.nga_accession,
    medium: c.specifications, dimensions: c.dimensions, url: c.url,
  })));
}
