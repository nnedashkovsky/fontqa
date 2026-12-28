/* The raw results as files. */

import { $, state } from "./base.js";

/* ---------- downloads ---------- */
export function renderDownloads() {
  const names = Object.keys(state.results);
  if (!names.length) return;
  $("#downloads").innerHTML = names.map((k) => `<button class="btn" data-dl="${k}">${k}.json</button>`).join("");
}
$("#downloads").addEventListener("click", (e) => {
  const b = e.target.closest("[data-dl]");
  if (!b) return;
  const blob = new Blob([JSON.stringify(state.results[b.dataset.dl], null, 1)], { type: "application/json" });
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: `browser-${b.dataset.dl}.json` });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});
