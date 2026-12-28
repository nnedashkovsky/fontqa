/* Test page, Glyphs: every glyph of a font, encoded or not. Search by name, character, code or glyph number; one glyph
   large with its nodes, metrics, anchors, the features that lead to it and from it, and the findings about it. */

import { $, esc, state } from "./base.js";
import { ask, bench, called, failed, glyphNames, indexOf, strip, turn } from "./bench.js";
import { openFinding } from "./report.js";

const PAGE = 120;
let shown = PAGE, chosen = "";

export async function drawGlyphs() {
  const mine = turn("glyphs");
  try {
    const ix = await indexOf();
    if (!mine()) return;
    const list = search(ix);
    $("#gl-n").textContent = `${list.length} of ${ix.glyphs.length}`;
    $("#gl-found").hidden = !bench.found;
    if (bench.found) $("#gl-found").textContent = `${bench.found.id} · ${bench.found.names.length} glyph${bench.found.names.length === 1 ? "" : "s"} ×`;
    const part = list.slice(0, shown);
    const pics = part.length ? await ask("outlines", { names: part.map((g) => g[0]), location: bench.loc }) : {};
    if (!mine()) return;
    $("#gl-grid").innerHTML = part.map((g) => {
      const o = pics[g[0]] || { d: "", box: null, w: g[2] };
      const code = g[1].length ? "U+" + g[1][0].toString(16).toUpperCase().padStart(4, "0") : "no code";
      return `<button type="button" class="gcell" data-g="${esc(g[0])}" title="${esc(g[0])}" aria-pressed="false">${strip([{ o, x: 0 }], ix, { height: 52 })}<b>${esc(g[0])}</b><small>${code}</small></button>`;
    }).join("") || `<p class="empty">No glyph matches.</p>`;
    $("#gl-more").hidden = list.length <= shown;
    if (!list.some((g) => g[0] === chosen)) chosen = (list.find((g) => g[0] === "A") || list.find((g) => g[1].length && g[1][0] > 0x20) || list[0] || [""])[0];
    if (chosen) await showGlyph(chosen);
    else $("#gl-one").innerHTML = "";
  } catch (err) { if (mine()) $("#gl-grid").innerHTML = failed(err); }
}

function search(ix) {
  const q = $("#gl-q").value.trim(), set = $("#gl-set").value;
  let list = ix.glyphs;
  if (bench.found) list = bench.found.names.map((n) => ix.glyphs[ix.byName.get(n)]).filter(Boolean);
  if (set === "coded") list = list.filter((g) => g[1].length);
  if (set === "bare") list = list.filter((g) => !g[1].length);
  if (set === "marks") list = list.filter((g) => g[3] === "mark");
  if (!q) return list;
  const gid = q.match(/^#(\d+)$/), code = q.match(/^(?:U\+|0x)([0-9a-f]{1,6})(?:-(?:U\+|0x)?([0-9a-f]{1,6}))?$/i);
  if (gid) return ix.glyphs[+gid[1]] ? [ix.glyphs[+gid[1]]] : [];
  if (code) {
    const a = parseInt(code[1], 16), b = parseInt(code[2] || code[1], 16);
    return list.filter((g) => g[1].some((cp) => cp >= a && cp <= b));
  }
  // one character is itself first, then the names that begin with it; several are part of a name, or a text to take apart
  const one = [...q].length === 1 ? ix.byChar.get(q.codePointAt(0)) : undefined;
  const low = q.toLowerCase();
  const named = list.filter((g) => g[0].toLowerCase().includes(low));
  if (one !== undefined) {
    const g = ix.glyphs[one];
    return [g, ...list.filter((x) => x !== g && (x[0] === g[0] || x[0].startsWith(g[0] + ".") || x[0].startsWith(g[0] + "_")))];
  }
  return named.length ? named : glyphNames(q, ix).map((n) => ix.glyphs[ix.byName.get(n)]);
}

async function showGlyph(name) {
  const mine = turn("glyph");
  chosen = name;
  document.querySelectorAll("#gl-grid .gcell").forEach((b) => {
    b.classList.toggle("on", b.dataset.g === name);
    b.setAttribute("aria-pressed", b.dataset.g === name);
  });
  try {
    const ix = await indexOf();
    const g = await ask("glyph", { name, location: bench.loc });
    if (!mine()) return;
    const hex = (cp) => "U+" + cp.toString(16).toUpperCase().padStart(4, "0");
    const link = (n) => `<button type="button" class="gl-link" data-g="${esc(n)}" title="${esc(n)}">${esc(called(n, ix))}</button>`;
    const rule = (r) => `<li><code>${esc(r.tag)}</code> ${r.in.map(link).join(" + ")} → ${r.out.slice(0, 6).map(link).join(r.kind === "choice" ? " or " : " + ")}${r.out.length > 6 ? " …" : ""}</li>`;
    const list = (title, rows, draw) => (rows.length ? `<h3>${title}</h3><ul>${rows.slice(0, 12).map(draw).join("")}${rows.length > 12 ? `<li class="muted">and ${rows.length - 12} more</li>` : ""}</ul>` : "");
    const about = findingsOf(name, ix);
    const cp = (g.codes[0] || [])[0];
    $("#gl-one").innerHTML = `<div class="gl-head"><b>${esc(g.name)}</b><span>#${g.gid}${g.class ? " · " + g.class : ""}</span></div>
      ${big(g, ix)}
      <label class="gl-nodes"><input type="checkbox" id="gl-pts"${points ? " checked" : ""}> Nodes and handles</label>
      <dl>${g.codes.map(([c, u]) => `<dt>${hex(c)}</dt><dd>${esc(u.toLowerCase()) || "—"}</dd>`).join("") || "<dt>Code</dt><dd>none: reached through a feature or as a component</dd>"}
      <dt>Width</dt><dd>${g.w}</dd>${g.box ? `<dt>Sidebearings</dt><dd>${g.lsb} · ${g.rsb}</dd><dt>Box</dt><dd>x ${g.box[0]}…${g.box[2]}, y ${g.box[1]}…${g.box[3]}</dd>` : "<dt>Outline</dt><dd>empty</dd>"}
      <dt>Contours</dt><dd>${g.contours}, ${g.nodes.length} nodes</dd>
      ${g.components.length ? `<dt>Built from</dt><dd>${g.components.map(link).join(" + ")}</dd>` : ""}</dl>
      ${list("Findings", about, (i) => `<li><button type="button" class="gl-link" data-finding="${esc(i.id)}">${esc(i.id)}</button> ${esc(i.summary)}</li>`)}
      ${list("Becomes", g.becomes, rule)}${list("Made by", g.made_by, rule)}
      ${list("Anchors" + (g.anchors.length && Object.keys(bench.loc).length ? " (at the default place)" : ""), g.anchors, (a) =>
    `<li><code>${a.at.join(", ")}</code> ${a.role} ${a.with.slice(0, 5).map(link).join(" ")}${a.count > 5 ? ` and ${a.count - 5} more` : ""}</li>`)}
      ${cp ? `<button type="button" class="btn" data-add="${cp}">Add to the text</button>` : ""}`;
  } catch (err) { if (mine()) $("#gl-one").innerHTML = failed(err); }
}

let points = false;
function big(g, ix) {
  const top = Math.max(...ix.lines.map((l) => l[1]), g.box ? g.box[3] : 0), low = Math.min(...ix.lines.map((l) => l[1]), g.box ? g.box[1] : 0);
  const pad = 0.05 * ix.upm, a = Math.min(0, g.box ? g.box[0] : 0) - pad, b = Math.max(g.w, g.box ? g.box[2] : 0) + pad, r = 0.007 * ix.upm;
  const y = (v) => -v, wide = b - a;
  const lines = ix.lines.map(([n, v]) => `<path class="ln" d="M${a} ${y(v)}h${wide}"/><text x="${b + 0.015 * ix.upm}" y="${y(v) + 0.009 * ix.upm}" font-size="${0.028 * ix.upm}">${n} ${v}</text>`).join("");
  const label = 0.3 * ix.upm;
  const nodes = points ? g.handles.map(([h, p]) => `<path class="hd" d="M${h[0]} ${y(h[1])}L${p[0]} ${y(p[1])}"/><circle class="off" cx="${h[0]}" cy="${y(h[1])}" r="${r * 0.7}"/>`).join("") +
    g.nodes.map(([px, py]) => `<rect class="on" x="${px - r}" y="${y(py) - r}" width="${2 * r}" height="${2 * r}"/>`).join("") : "";
  const anchors = g.anchors.map((x) => `<path class="an" d="M${x.at[0] - 2 * r} ${y(x.at[1])}h${4 * r}M${x.at[0]} ${y(x.at[1]) - 2 * r}v${4 * r}"><title>${x.at.join(", ")}</title></path>`).join("");
  return `<svg class="gl-big${points ? " pts" : ""}" viewBox="${a} ${-top - pad} ${wide + label} ${top - low + 2 * pad}" role="img" aria-label="${esc(g.name)}">${lines}
    <path class="sb" d="M0 ${-top}V${-low}M${g.w} ${-top}V${-low}"/><path class="gl" transform="scale(1,-1)" d="${g.d}"/>${nodes}${anchors}</svg>`;
}

/* findings of the last report that name this glyph in a file of this style */
function findingsOf(name, ix) {
  const issues = state.report && state.report.issues ? state.report.issues.issues : [];
  return issues.filter((i) => i.copy && i.files.includes(bench.path) && glyphNames(i.copy.text, ix, true).includes(name));
}

$("#gl-q").oninput = () => { shown = PAGE; clearTimeout(timer); timer = setTimeout(drawGlyphs, 200); };
let timer = 0;
$("#gl-set").onchange = () => { shown = PAGE; drawGlyphs(); };
$("#gl-more").onclick = () => { shown += PAGE; drawGlyphs(); };
$("#gl-found").onclick = () => { bench.found = null; drawGlyphs(); };
$("#bv-glyphs").addEventListener("change", (e) => { if (e.target.id === "gl-pts") { points = e.target.checked; showGlyph(chosen); } });
$("#bv-glyphs").addEventListener("click", (e) => {
  const g = e.target.closest("[data-g]"), f = e.target.closest("[data-finding]"), a = e.target.closest("[data-add]");
  if (g) showGlyph(g.dataset.g);
  if (f) openFinding(f.dataset.finding);
  if (a) {
    $("#tp-text").value += String.fromCodePoint(+a.dataset.add);
    a.textContent = "Added";
    setTimeout(() => { a.textContent = "Add to the text"; }, 1200);
  }
});
/* arrows walk the grid */
$("#gl-grid").addEventListener("keydown", (e) => {
  const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key], all = [...document.querySelectorAll("#gl-grid .gcell")], k = all.indexOf(document.activeElement);
  if (!step || k < 0 || !all[k + step]) return;
  e.preventDefault();
  all[k + step].focus();
  showGlyph(all[k + step].dataset.g);
});
