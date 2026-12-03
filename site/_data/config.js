// Site-wide switches. Change here, commit, and the next build picks them up.
// Everything specific to this catalogue's wording lives here, so a copy of the site for another
// catalogue starts by editing this file (see ARCHITECTURE.md, "Replicating the site").
export default {
  title: "Gemini G.E.L. Catalogue Raisonné",
  brand: { kicker: "Gemini G.E.L.", name: "Catalogue Raisonné", logo: "/assets/logo.png" },
  publisher: "National Gallery of Art, Washington",
  banner: "Experimental edition — not an official National Gallery of Art publication yet. Data and texts are under review.",
  footerSources: 'Catalogue data from the Gemini G.E.L. Online Catalogue Raisonné (National Gallery of Art, 2001–2024; archived by NGA Archives on Archive-It) and the <a href="https://github.com/NationalGalleryOfArt/opendata">NGA open data</a> (CC0).',
  asPublishedLine: "Text as published in the Gemini G.E.L. Online Catalogue Raisonné (National Gallery of Art, 2001–2024); archived December 2024.",
  citeAs: "Gemini G.E.L. Catalogue Raisonné",
  defaultCopyright: "© the artist and Gemini G.E.L.",
  imageCredit: "Image: National Gallery of Art, Washington",
  subtitle: "Prints and edition sculpture, 1966–2007, and later editions in the National Gallery of Art",
  edition: "Experimental edition",

  // Search engines: "noindex, nofollow" keeps every page out of search results while the edition is
  // experimental. Set to "" (or "index, follow") when NGA is ready for it to be found.
  robots: "noindex, nofollow",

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
