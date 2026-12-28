/* Test page, Variable: a place on the axes laid over a static font of the family, and the instances one under another. */

import { $, esc } from "./base.js";
import { ask, bench, current, faceStyle, failed, langAttr, signed, size, text, turn } from "./bench.js";

const plain = (s) => String(s || "").toLowerCase().replace(/[^a-z0-9]/g, "");
/* "Acme Sans VF" and "Acme Sans Variable" are the family Acme Sans */
const family = (r) => plain(r.fam.replace(/\b(vf|variable|var|gx)\b/gi, ""));
let picked = "";  // the static the visitor chose; empty: the one named like the instance

export async function drawVariable() {
  const mine = turn("variable");
  const me = current(), v = me && me.facts.variation;
  if (!v) { $("#vr-body").innerHTML = `<p class="empty">Choose a variable font in the list above.</p>`; $("#vr-pick").hidden = true; return; }
  const statics = bench.rows.filter((r) => !r.st.variable);
  $("#vr-pick").hidden = !statics.length;
  const at = v.instances.find((i) => v.axes.every((a) => Math.abs((i.coordinates[a.tag] ?? a.default) - (bench.loc[a.tag] ?? a.default)) < 0.5));
  const alike = at && statics.find((r) => (family(r) === family(me) && plain(r.st.subfamily) === plain(at.name)) ||
    plain(r.fam + r.st.subfamily) === family(me) + plain(at.name));  // "Acme Condensed" + "Bold" is the instance "Condensed Bold" of Acme
  const over = statics.find((r) => r.f.path === picked) || alike || null;
  $("#vr-static").innerHTML = `<option value="">${alike && !picked ? `the static named ${esc(at.name)}` : "the static of the same name"}</option>` +
    statics.map((r) => `<option value="${esc(r.f.path)}"${r.f.path === picked ? " selected" : ""}>${esc(r.fam)} ${esc(r.st.subfamily)}</option>`).join("");
  const instances = `<h3>Instances</h3><div class="vr-inst">${v.instances.map((i, n) =>
    `<button type="button" data-inst="${n}" class="${i === at ? "on" : ""}"><small>${esc(i.name)} · ${esc(Object.entries(i.coordinates).map(([t, x]) => `${t} ${x}`).join(", "))}</small><span${langAttr()} style="${faceStyle(me, { loc: i.coordinates })}font-size:${Math.min(size(), 40)}px">${esc(text())}</span></button>`).join("")}</div>`;
  try {
    const args = { text: text(), lang: bench.lang || null };
    const a = await ask("line", { ...args, location: bench.loc });
    const b = over ? await ask("line", args, over.f.path) : null;
    if (!mine()) return;
    $("#vr-body").innerHTML = (over ? overlay(a, b, over) : `<div class="vr-live"${langAttr()} style="${faceStyle(me)}font-size:${size()}px">${esc(text())}</div>
      <p class="ft-sum">${statics.length ? "Choose an instance, or a static font to lay under this one." : "Drop the static fonts of the family together with this one to lay them under it."}</p>`) + instances;
  } catch (err) { if (mine()) $("#vr-body").innerHTML = failed(err) + instances; }
}

function overlay(a, b, over) {
  const k = a.upm / b.upm, same = a.glyphs.length === b.glyphs.length;
  // each glyph is laid over its partner, so one difference does not push all that follow it aside
  const top = Math.max(...a.lines.map((l) => l[1]), ...Object.values(a.shapes).map((s) => (s.box ? s.box[3] : 0)));
  const low = Math.min(...a.lines.map((l) => l[1]), ...Object.values(a.shapes).map((s) => (s.box ? s.box[1] : 0)));
  const step = same ? a.glyphs.map((g, i) => Math.max(g.ax, b.glyphs[i].ax * k)) : null;
  const rows = [[]];
  let x = 0;
  const wide = 9 * a.upm;
  a.glyphs.forEach((g, i) => {  // lines of about nine ems
    if (x > wide && a.shapes[g.g].d === "") { rows.push([]); x = 0; return; }
    rows[rows.length - 1].push({ i, x });
    x += same ? step[i] : g.ax;
  });
  if (a.rtl) rows.reverse();  // the text begins at the right end
  const n = (v) => Math.round(v * 10) / 10;
  const svg = rows.filter((r) => r.length).map((r) => {
    const body = r.map(({ i, x: at }) => {
      const g = a.glyphs[i], s = same ? b.glyphs[i] : null;
      return (s ? `<path class="st" transform="translate(${n(at)} 0) scale(${n(k * 1000) / 1000},${-n(k * 1000) / 1000})" d="${b.shapes[s.g].d}"/>` : "") +
        `<path class="vf" transform="translate(${n(at)} 0) scale(1,-1)" d="${a.shapes[g.g].d}"/>`;
    }).join("");
    return `<svg class="vr-over" viewBox="0 ${-top} ${wide * 1.12} ${top - low}" aria-hidden="true">${body}</svg>`;
  }).join("");
  const off = same ? a.glyphs.map((g, i) => ({ g: g.g, by: g.ax - b.glyphs[i].ax * k, other: g.g !== b.glyphs[i].g && b.glyphs[i].g })) : [];
  const differ = [...new Map(off.filter((o) => Math.abs(o.by) >= 1).map((o) => [o.g, o])).values()].sort((p, q) => Math.abs(q.by) - Math.abs(p.by));
  const total = a.width - b.width * k;
  return `${svg}<p class="ft-sum"><span class="key st"></span> ${esc(over.fam)} ${esc(over.st.subfamily)} (static) <span class="key vf"></span> this font at ${esc(Object.entries(bench.loc).map(([t, v]) => `${t} ${n(v)}`).join(", ") || "the default")}</p>
    <p class="ft-sum">${!same ? "The two fonts set this text with a different number of glyphs, so they cannot be laid over each other glyph by glyph." :
    Math.abs(total) < 1 ? "The line is equally long in both." : `The line is ${Math.abs(n(total))} units ${total > 0 ? "longer" : "shorter"} in the variable font, ${n(100 * Math.abs(total) / (b.width * k))} %.`}
    ${differ.length ? `Advance with kerning differs in: ${differ.slice(0, 12).map((o) => `<code>${esc(o.g)}</code> ${signed(o.by)}`).join(", ")}${differ.length > 12 ? ` and ${differ.length - 12} more` : ""}.` : same ? "Every advance agrees." : ""}</p>`;
}

export function resetVariable() { picked = ""; }
$("#vr-static").onchange = () => { picked = $("#vr-static").value; drawVariable(); };
