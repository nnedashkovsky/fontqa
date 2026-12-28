/* The Test page: its toolbar, its views, and the way in from a finding of the report. */

import { $, esc } from "./base.js";
import { ask, bench, current, glyphNames, indexOf, nameOf, rowOf, styleRows } from "./bench.js";
import { drawFamily, families, resetFamily } from "./family.js";
import { drawFeatures, pickFeature } from "./features.js";
import { drawGlyphs } from "./glyphs.js";
import { drawKerning } from "./kerning.js";
import { drawProof, setupProof } from "./proof.js";
import { showTab } from "./report.js";
import { drawVariable, resetVariable } from "./variable.js";

const VIEWS = { text: drawProof, glyphs: drawGlyphs, features: drawFeatures, kerning: drawKerning, family: drawFamily, variable: drawVariable };
const OWN_TEXT = "Hamburgefonstiv AVATAR Toffee fi fl 1/2 0123456789 ÀÉÎõüß ąęłż ăşţ";
let samples = {};  // path -> texts the font can set

/* a new set of files; the same set exported again keeps the style, the text and the view that are open */
export function renderTestPage(again) {
  const was = again && bench.path ? { path: bench.path, view: bench.view, loc: bench.loc } : null;
  bench.rows = styleRows();
  bench.sent = new Set();
  bench.index = {};
  bench.found = null;
  samples = {};
  resetVariable();
  resetFamily();
  $("#testpage").hidden = !bench.rows.length;
  if (!bench.rows.length) return;
  $("#tp-style").innerHTML = bench.rows.map((r) => `<option value="${esc(r.f.path)}">${esc(nameOf(r))}</option>`).join("");
  $("#nav-variable").hidden = !bench.rows.some((r) => r.st.variable);
  $("#nav-family").hidden = !families().length;
  $("#tp-sample").innerHTML = `<option value="own">Sample text…</option>`;
  setupProof();
  const same = was && bench.rows.find((r) => r.f.path === was.path);
  choose((same || bench.rows[0]).f.path);
  if (same && same.st.variable) moveTo(was.loc);
  open(was && (was.view !== "variable" || current().st.variable) && (was.view !== "family" || families().length) ? was.view : "text");
  setTimeout(loadSamples, 300);  // after an automatic inspection has been asked for: the report goes first
}

function choose(path) {
  bench.path = path;
  $("#tp-style").value = path;
  const v = current().facts.variation;
  bench.loc = v ? Object.fromEntries(v.axes.map((a) => [a.tag, a.default])) : {};
  $("#tp-axes").innerHTML = v ? v.axes.map((a) =>
    `<label>${esc(a.name || a.tag)} <input type="range" data-axis="${esc(a.tag)}" aria-label="${esc(a.name || a.tag)}" min="${a.min}" max="${a.max}" step="any" value="${a.default}"><span>${a.default}</span></label>`).join("") +
    `<select id="tp-inst" aria-label="Instance"><option value="">instance…</option>${v.instances.map((i, n) => `<option value="${n}">${esc(i.name)}</option>`).join("")}</select>` : "";
}
function moveTo(loc) {
  Object.assign(bench.loc, loc);
  document.querySelectorAll("#tp-axes [data-axis]").forEach((i) => {
    i.value = bench.loc[i.dataset.axis];
    i.nextElementSibling.textContent = Math.round(bench.loc[i.dataset.axis] * 10) / 10;
  });
}

function open(view) {
  bench.view = view;
  $("#tp-nav").querySelectorAll("[data-view]").forEach((b) => {
    b.classList.toggle("on", b.dataset.view === view);
    b.setAttribute("aria-pressed", b.dataset.view === view);
  });
  if (view === "variable" && !current().st.variable) choose(bench.rows.find((r) => r.st.variable).f.path);
  for (const name of Object.keys(VIEWS)) $("#bv-" + name).hidden = name !== view;
  $("#tp-ctl").hidden = view === "family";  // it shows every style, and glyphs instead of a text
  // Text shows every style at once and has axes of its own in each row
  $("#tp-pick").hidden = view === "text";
  $("#tp-axes").hidden = view === "text" || !current().st.variable;
  $("#tp-line").hidden = view === "glyphs";
  redraw();
}
function redraw() {
  missing();
  VIEWS[bench.view]();
}
/* the browser fills a gap with another font, which looks like a letter of this one: say so */
async function missing() {
  $("#tp-miss").hidden = true;
  if (["text", "glyphs", "family"].includes(bench.view)) return;
  const path = bench.path, text = $("#tp-text").value, ix = await indexOf().catch(() => null);
  if (!ix || path !== bench.path) return;
  const gone = [...new Set(text)].filter((c) => c.trim() && !ix.byChar.has(c.codePointAt(0)));
  $("#tp-miss").hidden = !gone.length;
  $("#tp-miss").textContent = `Not in this font, drawn by another one: ${gone.join(" ")}`;
}
let timer = 0;
function soon(ms = 250) {
  clearTimeout(timer);
  if (bench.view === "text") return redraw();
  timer = setTimeout(redraw, ms);
}

async function loadSamples() {
  const path = bench.path;
  if (!path || samples[path]) return fillSamples();
  try { samples[path] = await ask("samples"); } catch (err) { samples[path] = []; }
  if (path === bench.path) fillSamples();
}
function fillSamples() {
  const groups = new Map();
  (samples[bench.path] || []).forEach((s, n) => groups.set(s.group, [...(groups.get(s.group) || []), `<option value="${n}">${esc(s.name)}</option>`]));
  $("#tp-sample").innerHTML = `<option value="own">Sample text…</option>` + [...groups].map(([g, o]) => `<optgroup label="${esc(g)}">${o.join("")}</optgroup>`).join("");
}

/* ---------- from a finding of the report ---------- */
const FEATURE_OF = { "glyphs.tabular": "tnum", "layout.aalt": "aalt" };
export async function showOnBench({ id, check, text, file }) {
  const row = rowOf(file) || bench.rows[0];
  if (!row) return;
  showTab("testpage");
  if (row.f.path !== bench.path) choose(row.f.path);
  loadSamples();
  $("#testpage").scrollIntoView({ block: "start" });
  if (check === "layout.kern_shadowed") {
    const pairs = await ask("hidden_pairs");
    if (pairs.text) setText(pairs.text);
    return open("kerning");
  }
  if (check === "layout.kern_family") {  // the pairs themselves, with their values between the letters
    setText(text.replace(/\/\S+ ?/g, "").slice(0, 160) || OWN_TEXT);
    return open("kerning");
  }
  if (check === "vf.vs_static" && bench.rows.some((r) => r.st.variable)) {
    if (/[^/\s]/.test(text)) setText(text.replace(/\/\S+ ?/g, "").slice(0, 80) || OWN_TEXT);
    return open("variable");
  }
  if (FEATURE_OF[check]) { pickFeature(FEATURE_OF[check]); if (check === "glyphs.tabular") setText("0123456789"); return open("features"); }
  $("#gl-q").value = "";
  $("#gl-set").value = "";
  bench.found = { id, names: glyphNames(text, await indexOf(), true) };
  open("glyphs");
}
/* the family view asks for its glyph in the Glyphs view; a new report changes what stands out */
document.addEventListener("fontqa:glyphs", ({ detail: { path, id, names } }) => {
  if (path !== bench.path) choose(path);
  $("#gl-q").value = "";
  $("#gl-set").value = "";
  bench.found = { id, names };
  open("glyphs");
});
document.addEventListener("fontqa:report", () => { if (bench.rows.length && bench.view === "family") drawFamily(); });
function setText(s, lang = "") { $("#tp-text").value = s; bench.lang = lang; }

/* ---------- the toolbar ---------- */
$("#tp-nav").addEventListener("click", (e) => { const b = e.target.closest("[data-view]"); if (b) open(b.dataset.view); });
$("#tp-style").onchange = () => { bench.found = null; choose($("#tp-style").value); open(bench.view === "variable" && !current().st.variable ? "text" : bench.view); loadSamples(); };
$("#tp-sample").onchange = () => {
  const s = (samples[bench.path] || [])[+$("#tp-sample").value];
  if (s) setText(s.text, s.lang); else setText(OWN_TEXT);
  redraw();
};
$("#tp-text").oninput = () => { $("#tp-sample").value = "own"; soon(); };
$("#tp-size").oninput = () => { $("#tp-size-v").textContent = $("#tp-size").value; soon(); };
$("#tp-axes").addEventListener("input", (e) => { if (e.target.dataset.axis) { $("#tp-inst").value = ""; moveTo({ [e.target.dataset.axis]: +e.target.value }); soon(120); } });
$("#tp-axes").addEventListener("change", (e) => {
  if (e.target.id !== "tp-inst" || e.target.value === "") return;
  moveTo(current().facts.variation.instances[+e.target.value].coordinates);
  redraw();
});
$("#bv-variable").addEventListener("click", (e) => {
  const b = e.target.closest("[data-inst]");
  if (!b) return;
  $("#tp-inst").value = b.dataset.inst;
  moveTo(current().facts.variation.instances[+b.dataset.inst].coordinates);
  redraw();
});
