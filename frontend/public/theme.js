// Applied before first paint to avoid a flash. A file, not inline, so the CSP can stay strict.
(function () {
  var saved = null;
  try {
    saved = localStorage.getItem("theme");
  } catch {
    // storage is blocked: follow the system setting
  }
  var dark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = dark ? "dark" : "light";
})();
