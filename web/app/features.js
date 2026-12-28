/* Test page, Features: a text with one feature off and on, what was replaced glyph by glyph, and everything the feature holds. */

import { $, esc } from "./base.js";
import { ask, bench, called, current, faceStyle, failed, indexOf, langAttr, size, strip, text, turn } from "./bench.js";

let tag = "", value = 1, start = 0;
export function pickFeature(t) { tag = t; value = 1; start = 0; }

export async function drawFeatures() {
  const mine = turn("features");
  try {
    const list = await ask("features");
    if (!mine()) return;
    if (!list.length) { $("#ft-tags").innerHTML = ""; $("#ft-body").innerHTML = `<p class="empty">This font has no OpenType features.</p>`; return; }
    if (!list.some((f) => f.tag === tag)) tag = (list.find((f) => f.count && f.tag !== "aalt") || list[0]).tag;
    $("#ft-tags").innerHTML = list.map((f) => `<button type="button" class="chip${f.tag === tag ? " on" : ""}" aria-pressed="${f.tag === tag}" data-tag="${esc(f.tag)}" title="${esc(f.name)}">${esc(f.tag)}${f.count ? ` <small>${f.count}</small>` : ""}</button>`).join("");
    const f = list.find((x) => x.tag === tag), ix = await indexOf();
    const rows = await ask("feature_rows", { tag, start });
    if (value > rows.choices) value = 1;
    const both = await ask("before_after", { text: text(), tag, value, location: bench.loc, lang: bench.lang || null });
    if (!mine()) return;
    const names = new Set();
    const changed = both.parts.filter((p) => p.change === "glyphs"), moved = both.parts.filter((p) => p.change === "moved");
    const seen = new Set(), uniq = changed.filter((p) => { const k = JSON.stringify([p.off.map((x) => x.g), p.on.map((x) => x.g)]); return !seen.has(k) && seen.add(k); }).slice(0, 60);
    for (const p of uniq) [...p.off, ...p.on].forEach((x) => names.add(x.g));
    for (const r of rows.rows.slice(0, 80)) [...r.in, ...r.out].forEach((x) => names.add(x));
    const pics = names.size ? await ask("outlines", { names: [...names].slice(0, 400), location: bench.loc }) : {};
    if (!mine()) return;
    const blank = { d: "", box: null, w: ix.upm / 4 };
    const run = (gs, h, rtl) => { let x = 0; return strip((rtl ? [...gs].reverse() : gs).map((g) => { const o = pics[g] || blank, at = x; x += o.w; return { o, x: at }; }), ix, { height: h }); };
    const said = (gs) => gs.map((g) => esc(g)).join(" + ") || "nothing";
    const line = (on) => `<div class="ft-line"><span>${on ? "on" : "off"}</span><div${langAttr()} style="${faceStyle(current(), { feats: `"${tag}" ${on ? value : 0}` })}font-size:${size()}px">${esc(text())}</div></div>`;
    const gap = both.width[1] - both.width[0];
    $("#ft-body").innerHTML = `<div class="ft-title"><b>${esc(f.own || f.name)}</b> <code>${esc(tag)}</code>${f.own ? ` <span class="muted">${esc(f.name)}</span>` : ""}
        ${f.context ? `<span class="muted">partly in context only</span>` : ""}
        ${rows.choices > 1 ? `<label>Alternate <input type="number" id="ft-value" min="1" max="${rows.choices}" value="${value}"> of ${rows.choices}</label>` : ""}</div>
      ${line(0)}${line(1)}
      <p class="ft-sum">${changed.length ? `${changed.length} replacement${changed.length > 1 ? "s" : ""} in this text` : moved.length ? "The same glyphs, in other places" : `${esc(tag)} changes nothing in this text`}${gap ? `, the line is ${Math.abs(gap)} units ${gap > 0 ? "longer" : "shorter"}` : ""}.
        ${rows.sample && !changed.length ? `<button type="button" class="btn" id="ft-try" data-text="${esc(rows.sample)}">Try a text it works on</button>` : ""}</p>
      <div class="ft-swaps">${uniq.map((p) => `<div class="swap"><div>${run(p.off.map((x) => x.g), 56, p.rtl)}<i>→</i>${run(p.on.map((x) => x.g), 56, p.rtl)}</div><small>${said(p.off.map((x) => x.g))} → ${said(p.on.map((x) => x.g))}</small></div>`).join("")}</div>
      ${rows.total ? `<h3>Everything ${esc(tag)} holds · ${rows.total}</h3><div class="ft-all">${rows.rows.slice(0, 80).map((r) =>
    `<div class="swap small" title="${esc(r.kind)}${r.context ? ", in context" : ""}"><div>${run(r.in, 34, r.rtl)}<i>→</i>${r.kind === "choice" ? r.out.map((o) => run([o], 34)).join("") : run(r.out, 34, r.rtl)}</div><small>${r.in.map((g) => esc(called(g, ix))).join(" ")} → ${r.out.map(esc).join(r.kind === "choice" ? " or " : " ")}${r.more ? ` and ${r.more} more` : ""}</small></div>`).join("")}</div>
      ${rows.total > 80 ? `<div class="ft-pages"><button type="button" class="btn" data-step="-80"${start ? "" : " disabled"}>Previous</button><span>${start + 1}–${Math.min(start + 80, rows.total)} of ${rows.total}</span><button type="button" class="btn" data-step="80"${start + 80 < rows.total ? "" : " disabled"}>Next</button></div>` : ""}` : ""}`;
  } catch (err) { if (mine()) $("#ft-body").innerHTML = failed(err); }
}

$("#bv-features").addEventListener("click", (e) => {
  const t = e.target.closest("[data-tag]"), go = e.target.closest("[data-step]"), tryIt = e.target.closest("#ft-try");
  if (t) { pickFeature(t.dataset.tag); drawFeatures().then(() => { const b = document.querySelector(`#ft-tags [data-tag="${tag}"]`); if (b) b.focus(); }); }
  if (go) { start = Math.max(0, start + +go.dataset.step); drawFeatures(); }
  if (tryIt) { $("#tp-text").value = tryIt.dataset.text; drawFeatures(); }
});
$("#bv-features").addEventListener("change", (e) => {
  if (e.target.id === "ft-value") { value = Math.max(1, Math.min(+e.target.max, Math.round(+e.target.value) || 1)); drawFeatures(); }
});
