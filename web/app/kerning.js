/* Test page, Kerning: every pair of the text with the value that is applied, the rule it comes from, and the same pair
   in the other styles of the family (or in the instances of a variable font). */

import { $, esc } from "./base.js";
import { ask, bench, called, current, failed, indexOf, signed, strip, text, turn } from "./bench.js";

const OTHERS = 12;

export async function drawKerning() {
  const mine = turn("kerning");
  try {
    const ix = await indexOf(), lang = bench.lang || null, me = current();
    const here = await ask("kerning", { text: text(), location: bench.loc, lang });
    if (!mine()) return;
    const seen = new Set();
    const pairs = here.pairs.filter((p) => { const k = p.a + " " + p.b; return !seen.has(k) && seen.add(k); });
    const pics = await ask("outlines", { names: [...new Set(pairs.flatMap((p) => [p.a, p.b]))], location: bench.loc });
    if (!mine()) return;
    const v = me.facts.variation;
    const others = (v ? v.instances.map((i) => ({ name: i.name, path: bench.path, loc: i.coordinates }))
      : relatives(me).map((r) => ({ name: r.fam === me.fam ? r.st.subfamily : `${r.fam} ${r.st.subfamily}`, path: r.f.path, loc: null }))).slice(0, OTHERS);
    draw(ix, here, pairs, pics, others);
    for (const o of others) {  // one after another: the first table is there at once, the columns fill in
      const got = await ask("kerning", { text: text(), location: o.loc, lang }, o.path);
      if (!mine()) return;
      o.at = new Map(got.pairs.map((p) => [p.at.join(), p.value]));
      draw(ix, here, pairs, pics, others);
    }
  } catch (err) { if (mine()) $("#kr-body").innerHTML = failed(err); }
}

/* the other styles of the family; widths and optical sizes often carry a family name of their own ("Acme Condensed") */
function relatives(me) {
  const first = (r) => r.fam.split(/\s+/)[0], rest = bench.rows.filter((r) => r !== me && !r.st.variable);
  return [...rest.filter((r) => r.fam === me.fam), ...rest.filter((r) => r.fam !== me.fam && first(r) === first(me))];
}

function draw(ix, here, pairs, pics, others) {
  const open = new Set([...document.querySelectorAll("#kr-body details[open]")].map((d) => d.dataset.pair));
  const only = $("#kr-only").checked, blank = { d: "", box: null, w: ix.upm / 4 };
  const list = pairs.filter((p) => !only || p.value || p.hidden.length || others.some((o) => o.at && o.at.get(p.at.join())));
  const kerned = pairs.filter((p) => p.value).length, lost = pairs.filter((p) => p.hidden.length).length;
  const picture = (p) => {
    const [a, b] = (p.rtl ? [p.b, p.a] : [p.a, p.b]).map((g) => pics[g] || blank), k = p.value || 0, x = a.w + k;
    const top = Math.max(...ix.lines.map((l) => l[1])), low = Math.min(...ix.lines.map((l) => l[1]));
    // the strip is the space the kern takes away or adds
    const band = k ? `<rect class="${k < 0 ? "in" : "out"}" x="${Math.min(a.w, x)}" y="${-top}" width="${Math.abs(k)}" height="${top - low}"/>` : "";
    return strip([{ o: a, x: 0 }, { o: b, x }], ix, { height: 62, extra: band });
  };
  const members = (names, n) => names.map((g) => `<span title="${esc(g)}">${esc(called(g, ix))}</span>`).join(" ") + (n > names.length ? ` and ${n - names.length} more` : "");
  const where = (r) => (r.kind === "table" ? "the old kern table" : `lookup ${r.lookup}, subtable ${r.subtable}`);
  const source = (r) => (r.kind === "pair" ? `<b>This pair</b> · ${where(r)}` : r.kind === "table" ? `<b>This pair</b> · ${where(r)}` :
    `<b>${r.empty ? "Classes, no value" : "Classes"}</b> · ${where(r)}`) + (r.varies ? ` · ${signed(r.value) || 0} at the default, varies` : "");
  const more = (p) => p.sources.filter((r) => r.kind === "class").map((r) =>
    `<div class="cls"><i>first</i> ${members(r.left, r.lefts)}<br><i>second</i> ${r.rest ? "every glyph without a class" : members(r.right, r.rights)}</div>`).join("") +
    p.hidden.map((r) => `<div class="lost"><b>${signed(r.value)}</b> in ${where(r)} never applies: an earlier rule answers first</div>`).join("");
  $("#kr-body").innerHTML = `<p class="ft-sum">${here.table ? `${kerned} of ${pairs.length} different pairs are kerned${here.table === "kern" ? ", by the old kern table" : ""}${lost ? `, <b class="bad">${lost} ${lost > 1 ? "hold" : "holds"} a value that never applies</b>` : ""}.` : "This font has no kerning."}</p>
    ${list.length ? `<div class="scroll"><table class="kr"><thead><tr><th>Pair</th><th class="num">Units</th><th>Where it comes from</th>${others.map((o) => `<th class="num other" title="${esc(o.path)}">${esc(o.name)}</th>`).join("")}</tr></thead><tbody>${list.map((p) => {
    const key = esc(p.a + " " + p.b), extra = more(p), rules = p.sources.map(source).join("<br>") || "<span class='muted'>no rule</span>";
    return `<tr><td>${picture(p)}<small>${esc(p.a)} ${esc(p.b)}</small></td><td class="num val">${p.value === null ? "?" : signed(p.value) || 0}</td>
      <td>${extra ? `<details data-pair="${key}"${open.has(p.a + " " + p.b) || p.hidden.length ? " open" : ""}><summary>${rules}</summary>${extra}</details>` : rules}</td>
      ${others.map((o) => { const x = o.at && o.at.get(p.at.join()); return `<td class="num">${!o.at ? "…" : x === undefined || x === null ? "—" : signed(x) || 0}</td>`; }).join("")}</tr>`;
  }).join("")}</tbody></table></div>` : here.table && only ? `<p class="empty">No pair of this text is kerned. Untick “Only kerned pairs” to see them all.</p>` : ""}
    ${others.length && here.table ? `<p class="muted kr-foot">${current().facts.variation ? "The columns are the instances of this font." : "The columns are the other styles, each in its own units."}</p>` : ""}`;
}

$("#kr-only").onchange = drawKerning;
