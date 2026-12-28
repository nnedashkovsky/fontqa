/* The set of fonts under inspection. */

import { $, state } from "./base.js";
import { renderDownloads } from "./downloads.js";
import { call, engineReady, progress } from "./engine.js";
import { loadFace } from "./files.js";
import { runInspection } from "./inspection.js";
import { renderInventory } from "./inventory.js";
import { renderProbeFiles } from "./probes.js";
import { resetReportView } from "./report.js";
import { renderTestPage } from "./testpage.js";

/* ---------- target set ---------- */
export async function setTarget(files) {
  if (!files.length) return;
  state.target = files;
  for (const k of ["inventory", "shape", "hyperglot", "fontbakery"]) delete state.results[k];
  $("#inventory").innerHTML = `<p class="empty">Reading ${files.length} files…</p>`;
  await Promise.all(files.map(loadFace));
  await engineReady;
  progress(0, files.length, "");
  const t0 = performance.now();
  const inv = await call("inventory", { role: "target", files: files.map(({ path, buf }) => ({ path, buf })) });
  inv.elapsed_ms = Math.round(performance.now() - t0);
  inv.browser_load = Object.fromEntries(files.map((f) => [f.path, f.ots]));
  state.results.inventory = inv;
  progress(0, 0);
  renderInventory();
  renderProbeFiles();
  renderTestPage();
  renderDownloads();
  $("#insp").hidden = false;
  $("#insp-result").innerHTML = "";
  $("#insp-state").textContent = "";
  resetReportView();
  // automatic only for small deliveries and for a visitor who has chosen a level before; never Font Bakery
  if ($("#opt-auto").checked && state.levelChosen && files.length <= 40 && !state.busy && state.lv) runInspection();
}
