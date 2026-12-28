/* Test page, Family: a glyph or a pair in every style of a family, side by side. On top the one that is asked for; below it all
   those where one style is not like the others, collected from the findings by core/odd.py. */

import { $, esc, state } from "./base.js";
import { ask, bench, failed, indexOf, rowOf, signed, turn } from "./bench.js";
import { openFinding } from "./report.js";

const FIRST = 6;          // rows of a finding shown before "Show all"
let family = "";          // the one that is shown, when there are several
let asked = null;         // the glyph or the pair the visitor typed
let only = "";            // the style whose rows alone are shown
let full = new Set();     // findings shown with all their rows
let open = null;          // the row whose styles stand large under it; "" when the visitor closed it
let drawn = new Map();    // file, place on the axes and item -> drawing, null when the style lacks the glyph
let cols = [], groups = [], rows = [];

export function resetFamily() { drawn = new Map(); full = new Set(); open = null; only = ""; }

/* ---------- styles ---------- */
const plain = (s) => String(s || "").toLowerCase().replace(/[\s_-]/g, "");
/* {key, name, cols: [{name, path, loc}]}: narrow before wide, upright before italic, light before heavy; a font with axes shows its named instances */
export function families() {
  const by = new Map();
  for (const r of bench.rows) {
    if (r.st.variable) {
      by.set(r.f.path, { key: r.f.path, name: `${r.fam}, instances`, cols: r.facts.variation.instances.map((i) => ({ name: i.name, path: r.f.path, loc: i.coordinates })) });
      continue;
    }
    const key = plain(r.fam) + (r.source ? " source" : "");
    if (!by.has(key)) by.set(key, { key, name: r.fam + (r.source ? ", sources" : ""), cols: [] });
    const s = r.facts.style;
    by.get(key).cols.push({ name: r.st.subfamily, path: r.f.path, loc: null, order: [s.width_class || 5, r.st.italic || s.italic_angle ? 1 : 0, s.weight_class || 400] });
  }
  const before = (a, b) => (a.order ? a.order.map((x, i) => x - b.order[i]).find((d) => d) || 0 : 0);
  return [...by.values()].filter((f) => f.cols.length > 1).map((f) => ({ ...f, cols: f.cols.sort(before) }));
}

/* ---------- what stands out ---------- */
const issueOf = (key) => state.report.issues.issues.find((i) => i.key === key);
const live = (key) => { const i = issueOf(key); return i && !i.settled; };
/* the table of the core for these styles, with the columns of the page and without what the project has settled */
function tableOf() {
  for (const t of (state.report && !cols[0].loc && state.report.issues.odd) || []) {
    const at = (file) => { const r = rowOf(file); return r ? cols.findIndex((c) => c.path === r.f.path) : -1; };
    if (!t.styles.some((s) => s.files.some((f) => at(f) >= 0))) continue;
    const placed = (o) => ({ ...o, n: at(o.file) });
    return {
      styles: t.styles.length,
      whole: t.whole.filter((w) => live(w.key)).map(placed).filter((w) => w.n >= 0),
      groups: t.groups.filter((g) => live(g.key)).map((g) => ({
        ...g, rows: g.rows.map((r) => ({ ...r, id: `${g.key} ${idOf(r)}`, odd: r.odd.map(placed).filter((o) => o.n >= 0) })).filter((r) => r.odd.length),
      })).filter((g) => g.rows.length),
    };
  }
  return null;
}
/* everything said about an item, whatever the finding */
const saidOf = (item) => groups.flatMap((g) => g.rows).filter((r) => idOf(r) === idOf(item)).flatMap((r) => r.odd);

const idOf = (item) => JSON.stringify([item.of, item.how]);
const char = (g) => (typeof g === "number" ? String.fromCodePoint(g) : `/${g}`);
const shows = (g) => typeof g === "number" && /[\p{L}\p{N}\p{P}\p{S}]/u.test(char(g));
const hex = (g) => (typeof g === "number" ? "U+" + g.toString(16).toUpperCase().padStart(4, "0") : g);
/* what a reader calls it: é, To, "e with U+0301" */
const called = (item) => (item.how === "set" ? `${shows(item.of[0]) ? char(item.of[0]) : hex(item.of[0])} with ${hex(item.of[1])}` :
  item.of.every(shows) ? item.of.map(char).join("") : item.of.map((g) => (shows(g) ? char(g) : hex(g))).join(" "));
const coded = (item) => (item.how === "set" ? "placed by the anchors" : item.of.every(shows) ? item.of.map(hex).join(" ") : "");
const link = (key) => { const i = issueOf(key); return `<button type="button" class="gl-link" data-finding="${esc(i.id)}" title="${esc(i.title)}">${esc(i.id)}</button>`; };
/* as the report says it: something to correct, or a question */
const verdict = (key) => (issueOf(key).action === "fix" ? `<small class="fix">Fix</small>` : "<small>Confirm</small>");
/* "outline.filled|counters filled in" -> Counters filled in */
const phrase = (key) => { const s = key.slice(key.indexOf("|") + 1).replace(/^\d+ /, ""); return s[0].toUpperCase() + s.slice(1); };

export async function drawFamily() {
  const mine = turn("family"), all = families();
  const f = all.find((x) => x.key === family) || all[0];
  $("#fm-fam").hidden = all.length < 2;
  if (!f) { $("#fm-one").innerHTML = ""; $("#fm-body").innerHTML = `<p class="empty">One style has no neighbours. Drop the other styles of the family together with it.</p>`; return; }
  family = f.key;
  cols = f.cols;
  if (only && !cols.some((c) => c.path === only)) only = "";
  $("#fm-fam").innerHTML = all.map((x) => `<option value="${esc(x.key)}"${x === f ? " selected" : ""}>${esc(x.name)}</option>`).join("");
  const t = tableOf();
  groups = t ? t.groups : [];
  if (!asked && !groups.length) asked = { of: [97], how: "" };  // nothing stands out: a letter to begin with
  body(t);
  const want = asked ? [{ ...asked, odd: saidOf(asked) }, ...rows] : rows;
  paint();
  try {
    for (let n = 0; n < cols.length; n++) {  // one style after another: the columns fill in
      const by = new Map();
      for (const r of want) {
        if (drawn.has(keyOf(r, n))) continue;
        const path = fileOf(r, n);
        by.set(path, [...(by.get(path) || []), r]);
      }
      for (const [path, some] of by) {
        const got = await ask("beside", { items: some.map(({ of, how }) => ({ of, how })), location: cols[n].loc }, path);
        if (!mine()) return;
        some.forEach((r, i) => drawn.set(keyOf(r, n), got[i]));
      }
      if (by.size) paint();
    }
  } catch (err) { if (mine()) $("#fm-body").insertAdjacentHTML("afterbegin", failed(err)); }
}
/* a finding may be about one export of a style and not the other: that one is drawn */
const fileOf = (r, n) => (r.odd || []).find((o) => o.n === n)?.file || cols[n].path;
const keyOf = (r, n) => `${fileOf(r, n)}|${cols[n].loc ? JSON.stringify(cols[n].loc) : ""}|${idOf(r)}`;

function body(t) {
  const col = cols.findIndex((c) => c.path === only), shown = groups.map((g) => ({ ...g, rows: col < 0 ? g.rows : g.rows.filter((r) => r.odd.some((o) => o.n === col)) })).filter((g) => g.rows.length);
  const count = cols.map((_, n) => groups.reduce((sum, g) => sum + g.rows.filter((r) => r.odd.some((o) => o.n === n)).length, 0));
  const n = new Set(groups.flatMap((g) => g.rows.map(idOf))).size, whole = t ? t.whole : [];
  const few = t ? Math.max(1, Math.floor(t.styles / 4)) : 1;
  const lead = !state.report ? "Run the inspection: glyphs that stand out in one style will be listed here." :
    cols[0].loc ? "Instances come from the same masters. Glyphs that stand out are listed for static styles and for sources." :
      cols.length < 3 ? "Two styles cannot outvote each other. From three styles on, glyphs that stand out in one of them are listed here." :
        !n && !whole.length ? "Nothing stands out: what the inspection found concerns several styles, not one." :
          !n ? "No single glyph stands out." :
            `<b>${n} ${n === 1 ? "glyph or pair stands" : "glyphs and pairs stand"} out</b> in ${few > 1 ? `up to ${few} styles` : "one style"} of ${t.styles}. What more styles have in common is in the report.`;
  const names = cols.map((c) => c.name), twice = (c) => names.indexOf(c.name) !== names.lastIndexOf(c.name);
  const by = new Map();  // one line for a finding, with all styles it names
  whole.forEach((w) => by.set(w.key + w.text, { ...w, names: [...(by.get(w.key + w.text)?.names || []), cols[w.n].name] }));
  rows = [];
  const html = shown.map((g) => {
    const some = full.has(g.key) || g.rows.length <= FIRST + 2 ? g.rows : g.rows.slice(0, FIRST);
    if (open === null) open = some[0].id;
    return `<tbody><tr class="fm-group"><th colspan="${cols.length + 2}" scope="colgroup">${esc(phrase(g.key))} ${link(g.key)} ${verdict(g.key)}</th></tr>` +
      some.map((r) => line(r, rows.push(r) - 1)).join("") +
      (some.length < g.rows.length ? `<tr><td colspan="${cols.length + 2}"><button type="button" class="btn" data-more="${esc(g.key)}">Show all ${g.rows.length}</button></td></tr>` :
        g.more ? `<tr><td colspan="${cols.length + 2}" class="muted">and ${g.more} more</td></tr>` : "") + `</tbody>`;
  }).join("");
  $("#fm-body").innerHTML = `<p class="ft-sum">${lead}</p>
    ${by.size ? `<ul class="fm-whole">${[...by.values()].map((w) => `<li><b>${esc(w.names.join(", "))}</b> ${esc(w.text)} ${link(w.key)}</li>`).join("")}</ul>` : ""}
    ${html ? `<div class="scroll fm-wrap"><table class="fm"><thead><tr><th>Glyph</th>${cols.map((c, i) => `<th scope="col">${count[i] ?
    `<button type="button" data-only="${i}" aria-pressed="${i === col}" title="${i === col ? "Show all styles" : `Show only what stands out in ${esc(c.name)}`}">${esc(c.name)} <small>${count[i]}</small></button>` :
    `<span>${esc(c.name)}</span>`}${twice(c) ? `<em title="${esc(c.path)}">${esc(c.path.split("/").pop().replace(/^.+(?=.{18}$)/, "…"))}</em>` : ""}</th>`).join("")}<th></th></tr></thead>${html}</table></div>` : ""}`;
}

function line(r, k) {
  const on = r.id === open;
  return `<tr data-row="${k}"${on ? ` class="on"` : ""}><th scope="row"><button type="button" class="fm-open" aria-expanded="${on}"><b>${esc(called(r))}</b> <code>${esc(coded(r))}</code>
    ${r.odd.slice(0, 3).map((o) => `<small><i>${esc(cols[o.n].name)}</i> ${esc(o.text)}</small>`).join("")}</button></th>
    ${cols.map((c, n) => `<td data-c="${n}"${r.odd.some((o) => o.n === n) ? ` class="odd"` : ""}></td>`).join("")}<td class="rest"></td></tr>
    ${on ? `<tr class="fm-large"><td colspan="${cols.length + 2}"><div class="fm-row" data-large="${k}"></div>
      <p class="muted">${unit(r)} <button type="button" class="gl-link" data-glyphs="${k}">Show in Glyphs</button></p></td></tr>` : ""}`;
}
const unit = (r) => (r.how === "kern" ? "The kerning between the two, in units of each font." : r.how === "set" ? "The mark stands where the anchors of the letter put it." : "Width, then left and right side bearing, in units of each font.");

/* ---------- drawings ---------- */
const n1 = (x) => Math.round(x * 10) / 10;
function picture(d, [low, high], height, line = false) {
  const pad = 0.03 * (high - low), scale = height / (high - low + 2 * pad), wide = d.width + 2 * pad;
  return `<svg viewBox="${n1(d.left - pad)} ${n1(-high - pad)} ${n1(wide)} ${n1(high - low + 2 * pad)}" width="${n1(wide * scale)}" height="${height}" aria-hidden="true">` +
    (line ? `<path class="base" d="M${n1(d.left - pad)} 0h${n1(wide)}"/>` : "") +
    d.items.map((i) => `<path class="gl" transform="translate(${n1(i.x)} ${n1(-(i.y || 0))}) scale(${d.k} ${-d.k})" d="${i.d}"/>`).join("") + `</svg>`;
}
/* one height for all styles of a row, so that sizes and baselines can be compared */
function frame(r) {
  const have = cols.map((_, n) => drawn.get(keyOf(r, n))).filter(Boolean);
  return [Math.min(0, ...have.map((d) => d.low)), Math.max(500, ...have.map((d) => d.high))];
}
const lacks = `<span class="none" title="This style does not have it">—</span>`;
function paint() {
  document.querySelectorAll("#fm-body tr[data-row]").forEach((tr) => {
    const r = rows[+tr.dataset.row], f = frame(r);
    tr.querySelectorAll("td[data-c]").forEach((td) => {
      const d = drawn.get(keyOf(r, +td.dataset.c));
      td.innerHTML = d === undefined ? "" : d ? picture(d, f, 46) : lacks;
    });
  });
  document.querySelectorAll("#fm-body [data-large]").forEach((el) => { el.innerHTML = large(rows[+el.dataset.large]); });
  const lost = asked && cols.every((_, n) => drawn.get(keyOf(asked, n)) === null);
  $("#fm-one").innerHTML = !asked ? "" : `<h3>${esc(called(asked))} <small>${esc(coded(asked))}</small></h3>` + (lost ? `<p class="muted">No style of this family has ${asked.of.length > 1 ? "both glyphs" : "it"}.</p>` :
    `<div class="fm-row">${large({ ...asked, odd: saidOf(asked) })}</div><p class="muted">${unit(asked)}</p>`);
}
/* a glyph in all styles, large, with the numbers a designer compares */
function large(r) {
  const f = frame(r);
  return cols.map((c, n) => {
    const d = drawn.get(keyOf(r, n)), odd = r.odd.filter((o) => o.n === n);
    const numbers = !d || r.how === "set" ? "" : r.how === "kern" ? `<small>${d.kern ? signed(d.kern) : "0"}</small>` :
      d.sides.map(([w, left, right]) => `<small>${w}${left === null ? "" : `<em>${left} · ${right}</em>`}</small>`).join("");
    return `<div${odd.length ? ` class="odd"` : ""}>${d === undefined ? "" : d ? picture(d, f, 118, true) : lacks}<b>${esc(c.name)}</b>${numbers}${[...new Set(odd.map((o) => o.text))].map((s) => `<small class="said">${esc(s)}</small>`).join("")}</div>`;
  }).join("");
}

/* ---------- the visitor ---------- */
/* "Ж", "To", "e" and a combining mark, "U+0416", "/a.ss01 /b" */
export function itemOf(text) {
  const of = [];
  for (const m of text.trim().matchAll(/\/([^/\s]+)|(?:U\+|0x)([0-9a-f]{4,6})|(\S)/giu)) of.push(m[1] ? m[1] : m[2] ? parseInt(m[2], 16) : m[3].codePointAt(0));
  if (!of.length || of.length > 2) return null;
  return { of, how: of.length < 2 ? "" : typeof of[1] === "number" && /\p{M}/u.test(char(of[1])) ? "set" : "kern" };
}
$("#fm-find").onsubmit = (e) => {
  e.preventDefault();
  const text = $("#fm-q").value, item = itemOf(text);
  $("#fm-say").textContent = text.trim() && !item ? "One glyph or a pair, please: longer texts are in the view Text." : "";
  if (text.trim() && !item) return;
  asked = item;
  drawFamily();
};
$("#fm-fam").onchange = () => { family = $("#fm-fam").value; open = null; only = ""; drawFamily(); };
function choose(k) {
  const { id } = rows[k];
  open = open === id ? "" : id;
  drawFamily();
  document.querySelector(`#fm-body tr[data-row="${rows.findIndex((r) => r.id === id)}"] .fm-open`)?.focus();
}
$("#bv-family").addEventListener("click", async (e) => {
  const on = (name) => e.target.closest(`[data-${name}]`)?.dataset[name];
  if (on("finding")) return openFinding(on("finding"));
  if (on("more")) { full.add(on("more")); return drawFamily(); }
  if (on("only")) { const { path } = cols[+on("only")]; only = only === path ? "" : path; open = null; return drawFamily(); }
  if (on("glyphs")) {
    const r = rows[+on("glyphs")], { path } = cols[r.odd[0].n], ix = await indexOf(path);
    const names = r.of.map((g) => (typeof g === "number" ? (ix.glyphs[ix.byChar.get(g)] || [])[0] : g)).filter(Boolean);
    return document.dispatchEvent(new CustomEvent("fontqa:glyphs", { detail: { path, id: called(r), names } }));
  }
  if (on("row")) choose(+on("row"));
});
/* arrows walk the rows, each opens under itself */
$("#bv-family").addEventListener("keydown", (e) => {
  const step = { ArrowDown: 1, ArrowUp: -1 }[e.key], tr = e.target.closest("tr[data-row]");
  if (!step || !tr || !rows[+tr.dataset.row + step]) return;
  e.preventDefault();
  open = "";
  choose(+tr.dataset.row + step);
});
