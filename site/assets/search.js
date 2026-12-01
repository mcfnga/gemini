// Search page: Pagefind's interface, prefilled from ?q= (kept in a file so the CSP can forbid inline scripts)
window.addEventListener("DOMContentLoaded", () => {
  const ui = new PagefindUI({
    element: "#search", showSubResults: false, showImages: false, pageSize: 20,
    translations: { placeholder: "Search the catalogue" },
  });
  const q = new URLSearchParams(location.search).get("q");
  if (q) ui.triggerSearch(q);
});
