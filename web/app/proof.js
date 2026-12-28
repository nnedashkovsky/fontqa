/* Test page, Text: every style once, live, with the features and axes the fonts have. It is the "set it and look"
   step an outside inspection did by installing the fonts; here nothing is installed. */

import { $, esc } from "./base.js";
import { bench, langAttr, nameOf, size, text } from "./bench.js";

const SKIP = new Set(["aalt", "ccmp", "locl", "mark", "mkmk", "rvrn", "init", "medi", "fina", "isol",
  "rlig", "abvm", "blwm", "dist", "curs", "vert", "vrt2", "vkrn", "fwid", "hwid"]);
const ON = new Set(["kern", "liga", "calt", "clig"]);
const STEPS = [96, 72, 48, 36, 24, 18, 14, 11, 9];
let feats = {};

export function setupProof() {
  const have = new Set();
  for (const r of bench.rows) {
    for (const t of ["GSUB", "GPOS"]) for (const x of (((r.facts.layout || {})[t] || {}).features || [])) if (!SKIP.has(x)) have.add(x);
  }
  feats = Object.fromEntries([...have].sort().map((t) => [t, feats[t] ?? ON.has(t)]));
  $("#tp-feats").innerHTML = Object.entries(feats).map(([t, on]) =>
    `<label class="${on ? "on" : ""}"><input type="checkbox" data-feat="${t}"${on ? " checked" : ""}>${t}</label>`).join("");
  $("#tp-rows").innerHTML = bench.rows.map((r, k) => {
    const v = r.facts.variation;
    const axes = v ? `<div class="tp-axes">` + v.axes.map((a) =>
      `<label>${esc(a.tag)} <input type="range" aria-label="${esc(a.tag)} axis, ${esc(r.fam)}" data-row="${k}" data-axis="${esc(a.tag)}" min="${a.min}" max="${a.max}" step="any" value="${a.default}"><span>${a.default}</span></label>`).join("") +
      `<select data-row="${k}" data-inst aria-label="Instance, ${esc(r.fam)}"><option value="">instance…</option>` + v.instances.map((i, n) =>
        `<option value="${n}">${esc(i.name)}</option>`).join("") + `</select></div>` : "";
    return `<div class="tp-row" data-k="${k}"${v ? ` data-vf="1"` : ""}>
      <div class="tl"><b>${esc(nameOf(r))}</b><span>${esc(r.f.path)}</span></div>
      ${axes}<div class="ts" style="font-family:'${r.f.face}',var(--mono)"></div></div>`;
  }).join("");
}

export function drawProof() {
  const ffs = Object.entries(feats).map(([t, on]) => `"${t}" ${on ? 1 : 0}`).join(", ");
  const fall = $("#tp-wf").checked;
  document.querySelectorAll("#tp-rows .tp-row").forEach((row) => {
    const ts = row.querySelector(".ts");
    if (fall) {
      ts.innerHTML = STEPS.map((s) => `<div class="wf"><small>${s}</small><span${langAttr()} style="font-size:${s}px">${esc(text())}</span></div>`).join("");
    } else {
      ts.textContent = text();
      if (bench.lang) ts.lang = bench.lang; else ts.removeAttribute("lang");
    }
    ts.style.fontSize = size() + "px";
    ts.style.fontFeatureSettings = ffs;
    if (row.dataset.vf) {
      ts.style.fontVariationSettings = [...row.querySelectorAll("input[data-axis]")].map((i) => {
        i.nextElementSibling.textContent = (+i.value).toFixed(i.value % 1 ? 1 : 0);
        return `"${i.dataset.axis}" ${i.value}`;
      }).join(", ");
    }
  });
}

$("#tp-wf").onchange = drawProof;
$("#tp-feats").addEventListener("change", (e) => {
  const t = e.target.dataset.feat;
  if (!t) return;
  feats[t] = e.target.checked;
  e.target.parentElement.classList.toggle("on", e.target.checked);
  drawProof();
});
$("#tp-rows").addEventListener("input", (e) => { if (e.target.dataset.axis) drawProof(); });
$("#tp-rows").addEventListener("change", (e) => {
  if (!("inst" in e.target.dataset) || e.target.value === "") return;
  const inst = bench.rows[+e.target.dataset.row].facts.variation.instances[+e.target.value];
  e.target.closest(".tp-row").querySelectorAll("input[data-axis]").forEach((i) => {
    if (i.dataset.axis in inst.coordinates) i.value = inst.coordinates[i.dataset.axis];
  });
  drawProof();
});
