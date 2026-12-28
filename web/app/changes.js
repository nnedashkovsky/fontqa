/* The Changes tab: this build against another one, given as fonts, as sources, as a snapshot, or picked from the builds
   kept in this browser (core/changes.py). */

import { $, esc, state } from "./base.js";
import { leaveBuilds, renderBuilds } from "./builds.js";
import { call, idle, progress } from "./engine.js";
import { dropFaces, dropZone, fromInput, loadFace, prepareSources, readAll } from "./files.js";
import { runInspection } from "./inspection.js";
import { onTab, showTab } from "./report.js";
import { postTheme } from "./theme.js";

const say = (html) => { $("#ch-state").innerHTML = html; };
const failed = (err) => say(`<span style="color:var(--warn)">${esc(String(err.message || err).split("\n").slice(-2).join(" "))}</span>`);
const slug = (s) => String(s || "fonts").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, "");
let turn = 0;      // a new set of fonts makes an answer that is still on its way worthless
let other = null;  // the build on the other side of the comparison: () => what the engine takes for it, with a name to call it by
let stale = false; // the fonts have changed since the comparison was made

/* a new set of files; the same set exported again is held against the same build once more */
export function resetChanges(again) {
  turn++;
  leaveBuilds();
  $("#changes").hidden = !state.target.length;
  if (again && other) { stale = true; refresh(); } else {
    other = null;
    stale = false;
    $("#ch-view").innerHTML = $("#ch-dl").innerHTML = "";
    say("");
  }
  if (!state.busy) renderBuilds();  // else after the inspection
}
function refresh() {
  if (stale && other && ($("#tabs").hidden || state.tab === "changes")) against(other);
}
onTab(refresh);

function save(name, text, type = "application/json") {
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([text], { type })), download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const target = () => ({ paths: state.target.map((f) => f.path), facts: state.results.inventory.files });

/* the findings of both builds are compared, so both are inspected, with the same checks */
async function inspected() {
  while (state.busy) await new Promise((r) => setTimeout(r, 200));
  if (!state.results.issues && state.lv) { await runInspection({ again: !!state.report }); showTab("changes"); }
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
    const out = await call("inspect", { role: "previous", paths, facts, ots: Object.fromEntries(files.map((f) => [f.path, f.ots])), attachments: false,
      fontJson: state.fontJson || null, fontbakery: now.options.fontbakery, level: now.level, preset: now.scope.preset, only: now.scope.selection,
      charsets: state.charsets.map(({ name, text, filename }) => ({ name, text, filename })) }).finally(() => { $("#insp-state").textContent = about; });
    issues = out.issues;
    older = { project: state.project?.key, paths, facts, older: { entry: { ...out.entry, when: out.entry.made }, issues } };
  }
  dropFaces(files);
  return { paths, facts, issues };
}
let older = null;  // an older build that was given: it joins the list, so that a glyph can be followed back to it
async function join() {
  const build = older;
  older = null;
  if (!build?.project || !build.older.entry.when) return;
  await idle();
  if (await call("remember", build).catch(() => false)) renderBuilds();
}

/* `find` gives the other side; what was compared before is left alone until there is something to show */
async function against(find) {
  if (!state.results.inventory) return;
  const mine = ++turn;
  other = find;
  stale = false;
  if (!$("#changes-frame")) $("#ch-dl").innerHTML = "";
  try {
    say("reading the other build…");
    const previous = await find();
    if (mine !== turn) return;
    say("comparing…");
    state.runStart = performance.now();
    const { name, ...side } = previous, out = await call("changes", { previous: side, ...target() });
    if (mine !== turn) return;
    if (out.error) throw new Error(out.error[0].toUpperCase() + out.error.slice(1));
    show(out, name);
  } catch (err) {
    if (mine !== turn) return;
    $("#ch-view").innerHTML = $("#ch-dl").innerHTML = "";
    other = null;
    failed(err);
  } finally {
    state.runStart = 0;
    progress(0, 0);
  }
}
export function compareWithPrevious(items) {
  const json = items.find((i) => /\.json$/i.test(i.path) && !/\.ufo\//i.test(i.path));
  let known = null;  // read once, compared as often as this build changes
  $("#ch-view").innerHTML = $("#ch-dl").innerHTML = "";
  older = null;
  return against(async () => {
    if (known) { await inspected(); return known; }
    if (!json) return (known = await previousFonts(await readAll(items)));
    let saved;
    try { saved = JSON.parse(await json.file.text()); } catch (err) { throw new Error("This file is not a build snapshot"); }
    await inspected();
    return (known = { saved });
  }).then(join);
}
/* a build of the list; the one that stood here last is compared by its fonts, so both drawings can be shown */
export function compareWithBuild(id) {
  return against(async () => {
    await inspected();
    const { stood, builds } = await call("builds", { project: state.project.key, facts: state.results.inventory.files });
    return { ...(id === stood ? { last: true } : { build: id }), name: builds.find((b) => b.id === id)?.when };
  });
}

function show({ result, html }, name) {
  const n = result.styles.filter((s) => s.changed).length;
  say(`${n} of ${result.styles.length} style${result.styles.length === 1 ? "" : "s"} changed${name ? ` since the build of ${esc(name)}` : ""}`);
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
    const data = await call("snapshot", { ...target(), project: state.project?.key });
    if (mine !== turn) return;
    const first = state.results.issues?.title || data.styles[0]?.label;
    save(`${slug(first)}-${new Date().toISOString().slice(0, 10)}.fontqa.json`, JSON.stringify(data));
    say("snapshot saved");
    renderBuilds();
  } catch (err) { failed(err); } finally { button.disabled = false; progress(0, 0); }
};
dropZone($("#drop-old"), compareWithPrevious);
$("#pick-old-files").onclick = () => $("#in-old-files").click();
$("#pick-old-dir").onclick = () => $("#in-old-dir").click();
for (const id of ["#in-old-files", "#in-old-dir"]) $(id).onchange = () => { compareWithPrevious(fromInput($(id))); $(id).value = ""; };
