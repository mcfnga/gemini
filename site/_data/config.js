// Site-wide switches. Change here, commit, and the next build picks them up.
export default {
  title: "Gemini G.E.L. Catalogue Raisonné",
  subtitle: "Prints and edition sculpture, 1966–2007, and later editions in the National Gallery of Art",
  edition: "Experimental edition",

  // Images: the works are in copyright (artists / ARS / Gemini G.E.L.). Gemini G.E.L. and NGA have
  // approved showing NGA's IIIF images on this site at up to 900 pixels (30 Nov 2026).
  //   "nga-iiif" – NGA's IIIF images, never larger than imageMaxPixels or NGA's own maxpixels (default)
  //   "none"     – no images; each entry links to its NGA collection page
  images: process.env.SITE_IMAGES || "nga-iiif",
  imageMaxPixels: 900,

  // Show Gemini editions from the NGA collection that are not yet catalogued (status: candidate).
  showCandidates: true,

  // Show entries still at status draft-pdf / draft-archive (with a draft banner).
  showDrafts: true,

  repo: process.env.GITHUB_REPOSITORY ? `https://github.com/${process.env.GITHUB_REPOSITORY}` : null,
  commit: (process.env.GITHUB_SHA || "local").slice(0, 7),
  builtAt: new Date().toISOString().slice(0, 10),
};
