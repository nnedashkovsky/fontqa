/* Light, dark, or as the system says; the report in its frame follows. */

import { $ } from "./base.js";

/* ---------- theme ---------- */
const THEMES = ["auto", "light", "dark"];
function applyTheme(t) {
  if (t === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = t;
  $("#theme").textContent = t;
  $("#theme").setAttribute("aria-label", `Colour theme: ${t}. Change`);
  postTheme(t);
}
export function postTheme(t) {
  for (const f of [$("#report-frame"), $("#report-next"), $("#changes-frame")]) {
    if (f && f.contentWindow) f.contentWindow.postMessage({ fontqa: "theme", t: t ?? theme }, "*");
  }
}
let theme = "auto";
try { theme = localStorage.getItem("fontqa:theme") || "auto"; } catch (e) {}
applyTheme(theme);
$("#theme").onclick = () => {
  theme = THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length];
  applyTheme(theme);
  try { localStorage.setItem("fontqa:theme", theme); } catch (e) {}
};
