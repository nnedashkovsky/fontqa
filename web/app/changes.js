/* The Changes tab: this build against the previous one, given as fonts, as sources or as a snapshot (core/changes.py). */

import { $, esc, state } from "./base.js";
import { call, progress } from "./engine.js";
import { dropZone, fromInput, loadFace, prepareSources, readAll } from "./files.js";
import { runInspection } from "./inspection.js";
import { showTab } from "./report.js";
import { postTheme } from "./theme.js";

const say = (html) => { $("#ch-state").innerHTML = html; };
const failed = (err) => say(`<span style="color:var(--warn)">${esc(String(err.message || err).split("\n").slice(-2).join(" "))}</span>`);
const slug = (s) => String(s || "fonts").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, "");
let turn = 0;  // a new set of fonts makes an answer that is still on its way worthless

export function resetChanges() {
  turn++;
  $("#changes").hidden = !state.target.length;
  $("#ch-view").innerHTML = "";
  $("#ch-dl").innerHTML = "";
  say("");
}

function save(name, text, type = "application/json") {
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([text], { type })), download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const target = () => ({ paths: state.target.map((f) => f.path), facts: state.results.inventory.files, issues: state.results.issues || null });

/* the findings of both builds are compared, so both are inspected, with the same checks */
async function inspected() {
  while (state.busy) await new Promise((r) => setTimeout(r, 200));
  if (!state.results.issues && state.lv) { await runInspection(); showTab("changes"); }
  return state.results.issues;
}

async function previousFonts(files) {
  files = await prepareSources(files);
  if (!files.length) throw new Error("There is no font, no source and no snapshot in these files");
  await Promise.all(files.map(loadFace));
  const facts = (await call("inventory", { role: "previous", files: files.map(({ path, buf }) => ({ path, buf })) })).files;
  const paths = files.map((f) => f.path), now = await inspected();
  let issues = null;
  if (now) {
    say("inspecting the previous build…");
    const about = $("#insp-state").textContent;  // the engine tells its stages there; this run is not the one shown
    issues = (await call("inspect", { role: "previous", paths, facts, ots: Object.fromEntries(files.map((f) => [f.path, f.ots])), attachments: false,
      fontJson: state.fontJson || null, fontbakery: now.options.fontbakery, level: now.level, preset: now.scope.preset, only: now.scope.selection,
      charsets: state.charsets.map(({ name, text, filename }) => ({ name, text, filename })) }).finally(() => { $("#insp-state").textContent = about; })).issues;
  }
  return { paths, facts, issues };
}

export async function compareWithPrevious(items) {
  if (!state.results.inventory) return;
  const mine = ++turn;
  $("#ch-view").innerHTML = $("#ch-dl").innerHTML = "";
  say("reading the previous build…");
  try {
    const json = items.find((i) => /\.json$/i.test(i.path) && !/\.ufo\//i.test(i.path));
    let previous;
    if (json) {
      let saved;
      try { saved = JSON.parse(await json.file.text()); } catch (err) { throw new Error("This file is not a build snapshot"); }
      await inspected();
      previous = { saved };
    } else previous = await previousFonts(await readAll(items));
    if (mine !== turn) return;
    say("comparing…");
    state.runStart = performance.now();
    const out = await call("changes", { previous, ...target() });
    if (mine !== turn) return;
    if (out.error) throw new Error(out.error[0].toUpperCase() + out.error.slice(1));
    show(out);
  } catch (err) {
    if (mine === turn) failed(err);
  } finally {
    state.runStart = 0;
    progress(0, 0);
  }
}

function show({ result, html }) {
  const n = result.styles.filter((s) => s.changed).length;
  say(`${n} of ${result.styles.length} style${result.styles.length === 1 ? "" : "s"} changed`);
  $("#ch-view").innerHTML = `<iframe id="changes-frame" title="What changed between the builds" sandbox="allow-scripts" allow="clipboard-write"></iframe>`;
  const frame = $("#changes-frame");
  frame.onload = () => postTheme();
  frame.srcdoc = html;
  $("#ch-dl").innerHTML = `<button class="btn" data-get="html">changes.html</button> <button class="btn" data-get="json">changes.json</button>`;
  const base = `${slug(result.title)}-${result.date}-changes`;
  $("#ch-dl").onclick = (e) => {
    const kind = e.target.dataset.get;
    if (kind === "html") save(base + ".html", html, "text/html");
    if (kind === "json") save(base + ".json", JSON.stringify(result, null, 1));
  };
}

$("#ch-save").onclick = async () => {
  if (!state.results.inventory) return;
  const mine = turn, button = $("#ch-save");
  button.disabled = true;
  try {
    await inspected();
    say("measuring this build…");
    const data = await call("snapshot", target());
    if (mine !== turn) return;
    const first = state.results.issues?.title || data.styles[0]?.label;
    save(`${slug(first)}-${new Date().toISOString().slice(0, 10)}.fontqa.json`, JSON.stringify(data));
    say("snapshot saved");
  } catch (err) { failed(err); } finally { button.disabled = false; progress(0, 0); }
};
dropZone($("#drop-old"), compareWithPrevious);
$("#pick-old-files").onclick = () => $("#in-old-files").click();
$("#pick-old-dir").onclick = () => $("#in-old-dir").click();
for (const id of ["#in-old-files", "#in-old-dir"]) $(id).onchange = () => { compareWithPrevious(fromInput($(id))); $(id).value = ""; };
