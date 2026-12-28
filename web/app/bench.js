/* What the views of the Test page share: the chosen style, the text, questions to the core, and small drawings. */

import { $, esc, state } from "./base.js";
import { call } from "./engine.js";

export const bench = {
  rows: [],        // one per style: {fam, st, f, facts}
  path: "",        // the file the views look at
  loc: {},         // its place on the axes, when it is variable
  view: "text",
  lang: "",        // language of the sample text, for locl
  sent: new Set(), // files whose facts the core has
  index: {},       // path -> {upm, lines, glyphs, byName, byChar}
  found: null,     // {id, names}: the glyphs of a finding the visitor came from
};

/* ---------- styles ---------- */
// one row per style: copies in App / Desktop / Web and in TTF / WOFF / WOFF2 are the same style
// (paired by file name without the lineage marker, as core/checks/lineage.py does)
const styleKey = (p) => p.split("/").pop().replace(/\.[^.]+$/, "")
  .replace(/(?<=[_\-\s])(a|w|d|app|web|desktop)(?=[_\-\s]|$)/gi, "").replace(/[_\-\s]+/g, "_").toLowerCase();

export function styleRows() {
  const inv = state.results.inventory;
  const byPath = Object.fromEntries(state.target.map((f) => [f.path, f]));
  const facts = Object.fromEntries(inv.files.map((f) => [f.path, f]));
  const rank = (f) => (/\.(ttf|otf)$/i.test(f.path) ? 0 : 2) + (/(^|\/)desktop\//i.test(f.path) ? 0 : 1);
  const best = new Map();
  for (const fam of inv.families) {
    for (const st of fam.styles) {
      for (const x of st.files) {
        const f = byPath[x.path];
        if (!f || !f.face) continue;
        const source = x.format === "UFO";  // a source stands beside its built font, not for it
        const key = styleKey(f.path) + (st.variable ? "|vf" : "") + (source ? "|source" : "");
        const cur = best.get(key);
        if (!cur || rank(f) < rank(cur.f)) best.set(key, { key, source, fam: fam.family, st, f, facts: facts[x.path] });
      }
    }
  }
  return [...best.values()].sort((a, b) =>
    (a.st.variable - b.st.variable) || a.fam.localeCompare(b.fam) ||
    ((a.st.weight_class || 0) - (b.st.weight_class || 0)) || (a.st.italic - b.st.italic) || a.st.subfamily.localeCompare(b.st.subfamily));
}
export const current = () => bench.rows.find((r) => r.f.path === bench.path);
export const nameOf = (r) => `${r.fam} ${r.st.subfamily}${r.st.variable ? " (variable)" : r.source ? " (source)" : ""}`;
/* the row that shows a file: itself, or the copy of the same style that stands for it */
export const rowOf = (path) => bench.rows.find((r) => r.f.path === path) ||
  bench.rows.find((r) => r.key.replace("|vf", "") === styleKey(path));

/* the style of an element that draws with a row's font */
export function faceStyle(r, { loc = bench.loc, feats = "" } = {}) {
  const at = r.facts.variation ? Object.entries(loc).map(([t, v]) => `"${t}" ${v}`).join(", ") : "";
  return `font-family:'${r.f.face}',var(--mono);${at ? `font-variation-settings:${at};` : ""}${feats ? `font-feature-settings:${feats};` : ""}`.replace(/"/g, "&quot;");
}
export const langAttr = () => (bench.lang ? ` lang="${esc(bench.lang)}"` : "");
export const text = () => $("#tp-text").value;
export const size = () => +$("#tp-size").value;

/* ---------- questions to the core ---------- */
export async function ask(fn, args = {}, path = bench.path) {
  const first = !bench.sent.has(path);
  bench.sent.add(path);
  const row = first && state.results.inventory.files.find((f) => f.path === path);
  return call("bench", { fn, path, facts: row || null, args });
}
/* only the newest answer of a view counts: what was asked a keystroke ago is dropped */
const turns = {};
export function turn(name) {
  const mine = (turns[name] = (turns[name] || 0) + 1);
  return () => mine === turns[name];
}
export async function indexOf(path = bench.path) {
  if (!bench.index[path]) {
    const x = await ask("index", {}, path);
    x.byName = new Map(x.glyphs.map((g, i) => [g[0], i]));
    x.byChar = new Map();
    x.glyphs.forEach((g, i) => g[1].forEach((cp) => x.byChar.set(cp, i)));
    bench.index[path] = x;
  }
  return bench.index[path];
}
/* "AB/A.ss01 /slash " as Copy for Glyphs writes it -> glyph names of this font; in the text of a finding a plain space only
   parts one kerning pair from the next (the glyph is written /space) */
export function glyphNames(string, ix, found = false) {
  const out = [];
  for (const m of string.matchAll(/\/([^/\s]+)(?: |$)|([^/])/gu)) {
    if (found && m[2] === " ") continue;
    const i = m[1] ? ix.byName.get(m[1]) : ix.byChar.get(m[2].codePointAt(0));
    if (i !== undefined && !out.includes(ix.glyphs[i][0])) out.push(ix.glyphs[i][0]);
  }
  return out;
}
/* what a reader calls a glyph: its character where there is one to show */
export function called(name, ix) {
  const cp = ((ix.glyphs[ix.byName.get(name)] || [])[1] || [])[0];
  return cp === undefined || !/[\p{L}\p{N}\p{P}\p{S}]/u.test(String.fromCodePoint(cp)) ? name : String.fromCodePoint(cp);
}

/* ---------- drawings ---------- */
const n1 = (x) => Math.round(x * 10) / 10;
/* glyphs one after another on one baseline: [{o: {d, box, w}, x}], all pictures of a font at one scale */
export function strip(items, ix, { height = 64, extra = "", from = null, to = null } = {}) {
  const top = Math.max(...ix.lines.map((l) => l[1]), ...items.map((i) => (i.o.box ? i.o.box[3] : 0)));
  const low = Math.min(...ix.lines.map((l) => l[1]), ...items.map((i) => (i.o.box ? i.o.box[1] : 0)));
  const a = from ?? Math.min(0, ...items.map((i) => i.x + (i.o.box ? i.o.box[0] : 0)));
  const b = to ?? Math.max(1, ...items.map((i) => i.x + Math.max(i.o.w, i.o.box ? i.o.box[2] : 0)));
  const scale = height / (top - low);
  return `<svg viewBox="${n1(a)} ${n1(-top)} ${n1(b - a)} ${n1(top - low)}" width="${n1((b - a) * scale)}" height="${height}" aria-hidden="true">${extra}` +
    items.map((i) => `<path class="${i.cls || "gl"}" transform="translate(${n1(i.x)} ${n1(-(i.y || 0))}) scale(1,-1)" d="${i.o.d}"/>`).join("") + `</svg>`;
}
export const signed = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(n1(v));
export const failed = (err) => `<p class="note">This could not be computed: ${esc(String(err.message || err).trim().split("\n").pop())}</p>`;
