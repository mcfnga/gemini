export const data = { permalink: "/data/catalogue.json", eleventyExcludeFromCollections: true };
export function render({ config, catalogue }) {
  return JSON.stringify({
    title: config.title, edition: config.edition, built: config.builtAt, commit: config.commit,
    entries: catalogue.works.map((w) => ({
      catnum: w.catnum, status: w.status, artist_no: w.artist_no, artist: w.artist, series: w.series || null,
      title: w.title, dates: w.dates, gemini: w.gemini || null, specifications: w.specifications || null,
      colors_or_sequence: w.colors_or_sequence || null, dimensions: w.dimensions || null,
      support: w.support || null, edition: w.edition || null, collaboration: w.collaboration || null,
      nga_objects: w.nga.objects.map((o) => ({ accession: o.accessionnum, objectid: o.objectid,
        impression: o.impression_type, url: o.nga_url })),
      url: w.url,
    })),
  });
}
