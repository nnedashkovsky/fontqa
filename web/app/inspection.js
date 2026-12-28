/* What to check (level, preset, single checks) and the run itself. */

import { $, esc, state } from "./base.js";
import { checked } from "./builds.js";
import { renderDownloads } from "./downloads.js";
import { call, headline, progress } from "./engine.js";
import { renderInspection } from "./report.js";

/* ---------- inspection ---------- */
state.fontJson = null;
// Designer: the drawing checks; Engineer: everything (core/levels.py draws the cards)
state.level = "designer";
try { state.level = localStorage.getItem("fontqa:level") || state.level; } catch (e) {}
if (state.level !== "designer" && state.level !== "engineer") state.level = "designer";
export function setupLevels(lv) {
  if (!lv || $("#lv-pick").childElementCount) return;
  state.lv = lv;
  try { state.levelChosen = !!localStorage.getItem("fontqa:level"); } catch (e) {}
  document.head.insertAdjacentHTML("beforeend", lv.css);
  $("#lv-pick").innerHTML = lv.panel;
  $("#setup").hidden = false;
  $("#lv-pick").onclick = (e) => {
    const b = e.target.closest(".lvcard");
    if (!b) return;
    state.level = b.dataset.level;
    state.levelChosen = true;
    state.selection = null;  // ids picked at another level may not exist at this one
    try { localStorage.setItem("fontqa:level", state.level); } catch (err) {}
    renderChoice();
  };
  $("#preset").onchange = () => {
    const v = $("#preset").value;
    if (v === "custom") return;
    state.preset = v;
    state.selection = null;
    renderChoice();
  };
  $("#check-list").onchange = () => {
    state.selection = new Set([...$("#check-list").querySelectorAll("input:checked")].map((i) => i.value));
    renderChoice();
  };
  renderChoice();
}
/* settings of a link; what this version does not know is left as it is */
export function useSettings({ level, preset, checks }) {
  if (level === "designer" || level === "engineer") { state.level = level; state.levelChosen = true; }
  if (preset in state.lv.presets) { state.preset = preset; state.selection = null; }
  if (checks && checks.length) state.selection = new Set(checks);
  renderChoice();
}
// the checks a level offers: everything for the engineer, the drawing checks for the designer
const levelChecks = () => state.lv.catalog.filter((c) => state.level === "engineer" || c.level === "designer");
const presetIds = (name) => {
  const pre = state.lv.presets[name]?.prefixes;
  return levelChecks().filter((c) => !pre || pre.some((p) => c.id.startsWith(p))).map((c) => c.id);
};
function renderChoice() {
  const lv = state.lv;
  $("#lv-pick").querySelectorAll(".lvcard").forEach((b) => {
    b.classList.toggle("on", b.dataset.level === state.level);
    b.setAttribute("aria-pressed", b.dataset.level === state.level);
  });
  $("#eng-opts").hidden = state.level !== "engineer";  // Font Bakery and font.json feed file-level checks
  const all = levelChecks();
  if (!state.selection && presetIds(state.preset).length === 0) state.preset = "all";
  const sel = state.selection;
  const options = Object.entries(lv.presets).filter(([n]) => n === "all" || presetIds(n).length)
    .map(([n, p]) => `<option value="${n}"${!sel && state.preset === n ? " selected" : ""}>${esc(p.title)} · ${presetIds(n).length}</option>`);
  if (sel) options.push(`<option value="custom" selected>Custom selection · ${sel.size}</option>`);
  $("#preset").innerHTML = options.join("");
  $("#preset-about").textContent = sel ? "checks ticked below" : lv.presets[state.preset].about;
  $("#setup-now").textContent = `${state.level === "designer" ? "Designer" : "Engineer"} · ${sel ? `custom selection · ${sel.size}` : `${lv.presets[state.preset].title} · ${presetIds(state.preset).length}`} checks`;
  const ticked = sel || new Set(presetIds(state.preset));
  let html = "", cat = "";
  for (const c of all) {
    if (c.category !== cat) { cat = c.category; html += `<div class="cat">${esc(cat)} · ${esc(lv.categories[cat] || "")}</div>`; }
    html += `<label><input type="checkbox" value="${esc(c.id)}"${ticked.has(c.id) ? " checked" : ""}> <span>${esc(c.title)}</span> <small>${esc(c.id)}</small></label>`;
  }
  $("#check-list").innerHTML = html;
}
/* `again`: the same set after a change; the report takes the place of the one that is open and nothing else moves */
export async function runInspection(opts = {}) {
  if (state.busy || !state.results.inventory) return null;
  const level = opts.level ?? state.level;
  const fontbakery = level === "engineer" && (opts.fontbakery ?? $("#opt-fb").checked);
  const only = opts.only ?? (state.selection ? [...state.selection] : null);
  const preset = only ? null : (opts.preset ?? (state.preset !== "all" ? state.preset : null));
  if (only && !only.length) { $("#insp-state").textContent = "pick at least one check"; return null; }
  const btn = $("#run-insp"), project = state.project, decided = project && project.decided;
  state.busy = true;
  btn.disabled = true;
  $("#insp-state").textContent = "running…";
  const t0 = performance.now();
  state.runStart = t0;
  state.stage = "";
  let next = null;  // another run right after this one
  try {
    const out = await call("inspect", {
      role: "target",
      paths: state.target.map((f) => f.path),
      facts: state.results.inventory.files,
      ots: Object.fromEntries(state.target.map((f) => [f.path, f.ots])),
      fontbakery,
      fontJson: state.fontJson,
      refs: state.refs.filter((f) => f.custom).map((f) => f.path),
      attachments: opts.attachments ?? true,
      profile: opts.profile,
      level,
      preset,
      only,
      charsets: state.charsets.map(({ name, text, filename }) => ({ name, text, filename })),
      project: project && !state.left.size ? project.key : null,  // a set with files taken out by hand is no build
      decided,
      when: new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16).replace("T", " "),
    });
    if (project && project.decided !== decided) {  // something was decided while the engine worked
      const rules = (d) => JSON.stringify([d.off, d.limits]);
      if (rules(project.decided) !== rules(decided)) next = { ...opts, again: true };
      else Object.assign(out, await call("settle", { decided: project.decided }));
    }
    progress(0, 0);
    state.results.issues = out.issues;
    state.report = out;
    const s = out.issues.summary.verdict, news = out.issues.since ? out.issues.since.new.length : 0;
    headline(news ? `${news} new` : s.fix ? `${s.fix} to fix` : s.confirm ? `${s.confirm} to confirm` : "all fine");
    const secs = (performance.now() - t0) / 1000;
    $("#insp-state").textContent = `done in ${secs >= 60 ? Math.floor(secs / 60) + " min " : ""}${Math.round(secs % 60)} s`;
    renderInspection(out, opts.look, !!(opts.again || opts.look));
    renderDownloads();
    checked();
    return out;
  } catch (err) {
    $("#insp-state").innerHTML = `<span style="color:var(--warn)">failed: ${esc(err.message.split("\n").slice(-2).join(" "))}</span>`;
  } finally {
    state.busy = false;
    state.runStart = 0;
    btn.disabled = false;
    headline();
    if (next) runInspection(next);
  }
}

$("#run-insp").onclick = () => runInspection();
try { $("#opt-auto").checked = localStorage.getItem("fontqa:autorun") !== "0"; } catch (e) {}
$("#opt-auto").onchange = () => { try { localStorage.setItem("fontqa:autorun", $("#opt-auto").checked ? "1" : "0"); } catch (e) {} };
