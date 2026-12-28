/* The set of fonts under inspection. */

import { $, baseName, esc, state } from "./base.js";
import { resetChanges } from "./changes.js";
import { renderDownloads } from "./downloads.js";
import { call, engineReady, headline, progress } from "./engine.js";
import { dropFaces, loadFace, prepareSources } from "./files.js";
import { runInspection } from "./inspection.js";
import { renderInventory } from "./inventory.js";
import { renderProbeFiles } from "./probes.js";
import { openProject } from "./project.js";
import { resetReportView } from "./report.js";
import { renderTestPage } from "./testpage.js";
import { toast } from "./toast.js";

const sha256 = async (buf) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", buf))].map((b) => b.toString(16).padStart(2, "0")).join("");
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
// where there is a set already its inventory stays, and the news stands at the foot of the window
const say = (text) => { if (state.results.inventory) toast(text); else $("#inventory").innerHTML = `<p class="empty">${esc(text)}</p>`; };
let line = Promise.resolve();  // one set after another

/* A set that shares most of its files with the present one is the same project exported again: only what changed is read,
   and the report, the tab and the test page stay as they are until the new report is there. Resolves to whether there is
   a set now. `watched`: the files come from the folder that is watched (watch.js), `said`: what changed there;
   `part`: a file was added or taken out by hand. */
export function setTarget(files, how) {
  line = line.catch(() => {}).then(() => take(files, how || {}));
  return line;
}

async function take(files, { watched = false, part = false, said = "" }) {
  if (!files.length) return false;
  if (!state.results.inventory) say(`Reading ${files.length} files…`);
  try {
    files = await prepareSources(files);
  } catch (err) {
    progress(0, 0);
    say(`The sources could not be read: ${err.message}`);
    return false;
  }
  if (watched) files = files.filter((f) => !state.left.has(f.path));
  else if (!part) state.left.clear();
  if (!files.length) { say("No fonts and no sources in these files."); return false; }
  files = [...new Map(files.map((f) => [f.path, f])).values()];  // a font beside the archive it is also in

  for (const f of files) f.sha ??= await sha256(f.buf);
  const had = new Map(state.target.map((f) => [f.path, f])), before = state.target;
  files = files.map((f) => (had.get(f.path)?.sha === f.sha ? had.get(f.path) : f)).sort((a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0));
  const again = !!state.results.inventory && files.filter((f) => had.has(f.path)).length * 2 >= Math.max(files.length, had.size);
  const fresh = files.filter((f) => had.get(f.path) !== f), gone = before.filter((f) => !files.includes(f));
  if (again && !fresh.length && !gone.length) {
    const brought = await openProject(state.results.inventory.title);  // decisions may have come with the same fonts
    if (brought && state.report) runInspection({ again });
    else if (!watched && !brought) toast("Nothing has changed in these files");
    return true;
  }

  while (state.busy) await new Promise((r) => setTimeout(r, 100));  // an inspection reads the files that stand there now
  $("#run-insp").disabled = true;
  try {
    for (const k of ["inventory", "issues", "shape", "hyperglot", "fontbakery"]) delete state.results[k];
    await Promise.all(fresh.map(loadFace));
    await engineReady;
    progress(0, files.length, "");
    const t0 = performance.now();
    const inv = await call("inventory", { role: "target", files: (again ? fresh : files).map(({ path, buf }) => ({ path, buf })), shas: Object.fromEntries(files.map((f) => [f.path, f.sha])), again });
    inv.elapsed_ms = Math.round(performance.now() - t0);
    inv.browser_load = Object.fromEntries(files.map((f) => [f.path, f.ots]));
    state.target = files;
    state.results.inventory = inv;
    dropFaces(gone);
  } finally {
    progress(0, 0);
    $("#run-insp").disabled = false;
  }
  if (!again) {
    $("#insp-result").innerHTML = "";
    $("#insp-state").textContent = "";
    headline("");
    resetReportView();
  }
  await openProject(state.results.inventory.title);
  renderInventory();
  renderProbeFiles();
  renderTestPage(again);
  renderDownloads();
  $("#insp").hidden = false;
  // one new file of the set that was here is mostly meant to go into it
  const twins = files.filter((f) => before.some((b) => baseName(b.path) === baseName(f.path)));
  if (!again && !watched && twins.length === files.length && files.length < before.length) {
    toast(`Only ${files.length === 1 ? baseName(files[0].path) : plural(files.length, "file")} now, of the ${before.length} files that were here`, `Put into that set`, () => setTarget(put(before, files), { part: true }));
  }

  // automatic only for small deliveries and for a visitor who has chosen a level before, or in place of the report that is open
  const auto = $("#opt-auto").checked && state.lv && (state.levelChosen && files.length <= 40 || again && state.report);
  if (auto || (again && watched && state.report)) {
    if (again) $("#insp-state").textContent = `${said || plural(fresh.length + gone.length, "file")} changed, checking again…`;
    runInspection({ again, fontbakery: again ? false : undefined });
  } else if (again && state.report) $("#insp-state").textContent = "the fonts have changed since this report";
  resetChanges(again);
  return true;
}

/* files into a set: one with the path or the name of a file that is there takes its place, the others join it */
function put(set, files) {
  const taken = new Map();
  const rest = set.filter((old) => {
    const twin = files.find((f) => !taken.has(f) && f.path === old.path) || files.find((f) => !taken.has(f) && baseName(f.path) === baseName(old.path));
    if (twin) taken.set(twin, old.path);
    return !twin;
  });
  return [...rest, ...files.map((f) => (taken.has(f) ? { ...f, path: taken.get(f) } : f))];
}
export async function addToTarget(files) {
  files = await prepareSources(files);
  if (!files.length) { toast("No fonts and no sources in these files"); return false; }
  for (const f of files) state.left.delete(f.path);
  return setTarget(put(state.target, files), { part: true });
}
export function removeFromTarget(path) {
  const rest = state.target.filter((f) => f.path !== path), was = state.target;
  if (!rest.length) return toast("This is the only file of the set");
  state.left.add(path);
  setTarget(rest, { part: true });
  toast(`Taken out of the set: ${baseName(path)}`, "Undo", () => { state.left.delete(path); setTarget(was, { part: true }); });
}
