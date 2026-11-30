import { HtmlBasePlugin } from "@11ty/eleventy";

export default function (eleventyConfig) {
  eleventyConfig.addPlugin(HtmlBasePlugin); // rewrites absolute links for PATH_PREFIX (GitHub Pages project sites)
  eleventyConfig.addPassthroughCopy({ "site/assets": "assets", "site/favicon.ico": "favicon.ico" });
  eleventyConfig.addWatchTarget("data/");
  eleventyConfig.addFilter("commas", (n) => Number(n).toLocaleString("en-US"));
  eleventyConfig.addFilter("json",(v) => JSON.stringify(v, null, 1));
  // IIIF URL fitting the image inside box×box, never above NGA's maxpixels for that image
  eleventyConfig.addFilter("iiif", (img, box = 900) => {
    if (!img) return null;
    const max = Math.min(box, img.maxpixels || box);
    return `${img.iiif}/full/!${max},${max}/0/default.jpg`;
  });
  return {
    dir: { input: "site", includes: "_includes", data: "_data", output: "_site" },
    pathPrefix: process.env.PATH_PREFIX || "/",
    markdownTemplateEngine: "njk",
    htmlTemplateEngine: "njk",
  };
}
