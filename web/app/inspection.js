/* What to check (level, preset, single checks) and the run itself. */

import { $, esc, state } from "./base.js";
import { renderDownloads } from "./downloads.js";
import { call, progress } from "./engine.js";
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
export async function runInspection(opts = {}) {
  if (state.busy) return null;
  const level = opts.level ?? state.level;
  const fontbakery = level === "engineer" && (opts.fontbakery ?? $("#opt-fb").checked);
  const only = opts.only ?? (state.selection ? [...state.selection] : null);
  const preset = only ? null : (opts.preset ?? (state.preset !== "all" ? state.preset : null));
  if (only && !only.length) { $("#insp-state").textContent = "pick at least one check"; return null; }
  const btn = $("#run-insp");
  state.busy = true;
  btn.disabled = true;
  $("#insp-state").textContent = "running…";
  const t0 = performance.now();
  state.runStart = t0;
  state.stage = "";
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
    });
    progress(0, 0);
    state.results.issues = out.issues;
    state.report = out;
    const secs = (performance.now() - t0) / 1000;
    $("#insp-state").textContent = `done in ${secs >= 60 ? Math.floor(secs / 60) + " min " : ""}${Math.round(secs % 60)} s`;
    renderInspection(out);
    renderDownloads();
    return out;
  } catch (err) {
    $("#insp-state").innerHTML = `<span style="color:var(--warn)">failed: ${esc(err.message.split("\n").slice(-2).join(" "))}</span>`;
  } finally {
    state.busy = false;
    state.runStart = 0;
    btn.disabled = false;
    document.title = "Font QA";
  }
}

$("#run-insp").onclick = () => runInspection();
try { $("#opt-auto").checked = localStorage.getItem("fontqa:autorun") !== "0"; } catch (e) {}
$("#opt-auto").onchange = () => { try { localStorage.setItem("fontqa:autorun", $("#opt-auto").checked ? "1" : "0"); } catch (e) {} };
