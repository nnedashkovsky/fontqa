/* The page: wires the drop zones to the modules and starts.

   The page owns files, browser font loading and drawing; the worker owns Python. */

import { $, FONT_RE, state } from "./base.js";
import { restoreCharsets } from "./charsets.js";
import { call, engineReady } from "./engine.js";
import { dropZone, fromInput, readAll } from "./files.js";
import { runInspection, setupLevels } from "./inspection.js";
import { compareUrl, compareWith, runProbe } from "./probes.js";
import { loadServerFolder, setRefs } from "./references.js";
import { setTarget } from "./target.js";

engineReady.then(() => { setupLevels(state.env.levels); restoreCharsets(); });

async function takeFontJson(items) {
  const fj = items.find((i) => /(^|\/)font\.json$/i.test(i.path));
  if (!fj) return false;
  try {
    state.fontJson = JSON.parse(await fj.file.text());
    $("#drop-fj").classList.add("has");
    $("#drop-fj").textContent = `font.json: ${state.fontJson.family || state.fontJson.project || "loaded"}`;
  } catch (e) { $("#drop-fj").textContent = "font.json could not be read"; }
  return true;
}
// a .ufo is a registered package on a Mac with a font editor, and Safari greys it out whatever the filter says: without the
// filter it can be picked, and comes over as a zip
if (/Safari\//.test(navigator.userAgent) && !/Chrome|Chromium|CriOS|Edg|OPR|Firefox|FxiOS/.test(navigator.userAgent)) for (const id of ["#in-files", "#in-old-files"]) $(id).removeAttribute("accept");
dropZone($("#drop"), async (items) => { await takeFontJson(items); await setTarget(await readAll(items)); });
dropZone($("#drop-fj"), async (items) => { await takeFontJson(items); });
$("#pick-files").onclick = () => $("#in-files").click();
$("#pick-dir").onclick = () => $("#in-dir").click();
$("#in-files").onchange = async () => { const it = fromInput($("#in-files")); await takeFontJson(it); await setTarget(await readAll(it)); $("#in-files").value = ""; };
$("#in-dir").onchange = async () => { const it = fromInput($("#in-dir")); await takeFontJson(it); await setTarget(await readAll(it)); $("#in-dir").value = ""; };
dropZone($("#drop-ref"), async (items) => {
  const mine = (await readAll(items.filter((i) => FONT_RE.test(i.path)))).map((f) => ({ ...f, path: "yours/" + f.path.split("/").pop(), custom: true }));
  await setRefs([...state.refs.filter((r) => !mine.some((m) => m.path === r.path)), ...mine]);
}, $("#in-ref"));
dropZone($("#drop-json"), async (items) => {
  for (const it of items.filter((i) => /\.json$/i.test(i.path))) {
    compareWith(JSON.parse(await it.file.text()), it.path.split("/").pop());
  }
}, $("#in-json"));
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => e.preventDefault());

/* ---------- service worker: the page starts without the network after the first visit ---------- */
// not on localhost: a worker there would hand out old code while the page is being edited
const local = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);
try {
  if ("serviceWorker" in navigator && (!local || localStorage.getItem("fontqa:sw") === "1")) {
    navigator.serviceWorker.register("../sw.js").catch(() => {});
  }
} catch (err) { /* private mode or blocked storage: the page works without it */ }

/* ---------- start ---------- */
(async () => {
  try {
    if (!local) throw new Error("only serve.py has a folder of references");
    await setRefs(await loadServerFolder("/refs/"));
  } catch (err) { $("#refs").innerHTML = `<p class="empty" style="margin:0">No reference fonts loaded. This is optional.</p>`; }
  const load = new URLSearchParams(location.search).get("load");
  if (load) {
    const parts = await Promise.all(load.split(",").map((u) => loadServerFolder("/" + u.replace(/^\//, ""))));
    await setTarget(parts.flat().sort((a, b) => a.path.localeCompare(b.path)));
  }
})();

window.checker = { state, call, runProbe, compareUrl, setTarget, loadServerFolder, runInspection };
