/* The Test page. */

import { $, esc, state } from "./base.js";

/* ---------- test page ---------- */
/* Every style once, live: text, size, OpenType features from the fonts themselves, and for
   variable fonts the axes and named instances. It is the "set it and look" step an outside inspection did by
   installing the fonts; here nothing is installed, the browser draws the dropped files. */
const TP_SKIP = new Set(["aalt", "ccmp", "locl", "mark", "mkmk", "rvrn", "init", "medi", "fina", "isol",
  "rlig", "abvm", "blwm", "dist", "curs", "vert", "vrt2", "vkrn", "fwid", "hwid"]);
const TP_ON = new Set(["kern", "liga", "calt", "clig"]);
const tp = { feats: {} };

export function renderTestPage() {
  const inv = state.results.inventory;
  const byPath = Object.fromEntries(state.target.map((f) => [f.path, f]));
  // one row per style: copies in App / Desktop / Web and in TTF / WOFF / WOFF2 are the same style
  // (paired by file name without the lineage marker, as core/checks/lineage.py does)
  const styleKey = (p) => p.split("/").pop().replace(/\.[^.]+$/, "")
    .replace(/(?<=[_\-\s])(a|w|d|app|web|desktop)(?=[_\-\s]|$)/gi, "").replace(/[_\-\s]+/g, "_").toLowerCase();
  const rank = (f) => (/\.(ttf|otf)$/i.test(f.path) ? 0 : 2) + (/(^|\/)desktop\//i.test(f.path) ? 0 : 1);
  const best = new Map();
  for (const fam of inv.families) {
    for (const st of fam.styles) {
      for (const x of st.files) {
        const f = byPath[x.path];
        if (!f || !f.face) continue;
        const key = styleKey(f.path) + (st.variable ? "|vf" : "");
        const cur = best.get(key);
        if (!cur || rank(f) < rank(cur.f)) best.set(key, { fam: fam.family, st, f, facts: inv.files.find((y) => y.path === f.path) });
      }
    }
  }
  const rows = [...best.values()].sort((a, b) =>
    (a.st.variable - b.st.variable) || a.fam.localeCompare(b.fam) ||
    ((a.st.weight_class || 0) - (b.st.weight_class || 0)) || (a.st.italic - b.st.italic) || a.st.subfamily.localeCompare(b.st.subfamily));
  const feats = new Set();
  for (const r of rows) {
    for (const t of ["GSUB", "GPOS"]) for (const x of (((r.facts.layout || {})[t] || {}).features || [])) if (!TP_SKIP.has(x)) feats.add(x);
  }
  tp.feats = Object.fromEntries([...feats].sort().map((t) => [t, tp.feats[t] ?? TP_ON.has(t)]));
  $("#tp-feats").innerHTML = Object.entries(tp.feats).map(([t, on]) =>
    `<label class="${on ? "on" : ""}"><input type="checkbox" data-feat="${t}"${on ? " checked" : ""}>${t}</label>`).join("");
  $("#tp-rows").innerHTML = rows.map((r, k) => {
    const v = r.facts.variation;
    const axes = v ? `<div class="tp-axes">` + v.axes.map((a) =>
      `<label>${esc(a.tag)} <input type="range" aria-label="${esc(a.tag)} axis, ${esc(r.fam)}" data-row="${k}" data-axis="${esc(a.tag)}" min="${a.min}" max="${a.max}" step="any" value="${a.default}"><span>${a.default}</span></label>`).join("") +
      `<select data-row="${k}" data-inst aria-label="Instance, ${esc(r.fam)}"><option value="">instance…</option>` + v.instances.map((i, n) =>
        `<option value="${n}">${esc(i.name)}</option>`).join("") + `</select></div>` : "";
    return `<div class="tp-row" data-k="${k}"${v ? ` data-vf="1"` : ""}>
      <div class="tl"><b>${esc(r.fam)} ${esc(r.st.subfamily)}</b><span>${esc(r.f.path)}</span>${v ? "<span>variable</span>" : ""}</div>
      ${axes}<div class="ts" style="font-family:'${r.f.face}',var(--mono)"></div></div>`;
  }).join("");
  tp.rows = rows;
  $("#testpage").hidden = !rows.length;
  applyTestPage();
}

function applyTestPage() {
  const text = $("#tp-text").value;
  const size = $("#tp-size").value;
  $("#tp-size-v").textContent = size;
  const ffs = Object.entries(tp.feats).map(([t, on]) => `"${t}" ${on ? 1 : 0}`).join(", ");
  document.querySelectorAll("#tp-rows .tp-row").forEach((row) => {
    const ts = row.querySelector(".ts");
    ts.textContent = text;
    ts.style.fontSize = size + "px";
    ts.style.fontFeatureSettings = ffs;
    if (row.dataset.vf) {
      const vals = [...row.querySelectorAll("input[data-axis]")].map((i) => {
        i.nextElementSibling.textContent = (+i.value).toFixed(i.value % 1 ? 1 : 0);
        return `"${i.dataset.axis}" ${i.value}`;
      });
      ts.style.fontVariationSettings = vals.join(", ");
    }
  });
}
$("#tp-text").oninput = applyTestPage;
$("#tp-size").oninput = applyTestPage;
$("#tp-feats").addEventListener("change", (e) => {
  const t = e.target.dataset.feat;
  if (!t) return;
  tp.feats[t] = e.target.checked;
  e.target.parentElement.classList.toggle("on", e.target.checked);
  applyTestPage();
});
$("#tp-rows").addEventListener("input", (e) => { if (e.target.dataset.axis) applyTestPage(); });
$("#tp-rows").addEventListener("change", (e) => {
  if (!("inst" in e.target.dataset) || e.target.value === "") return;
  const r = tp.rows[+e.target.dataset.row];
  const inst = r.facts.variation.instances[+e.target.value];
  e.target.closest(".tp-row").querySelectorAll("input[data-axis]").forEach((i) => {
    if (i.dataset.axis in inst.coordinates) i.value = inst.coordinates[i.dataset.axis];
  });
  applyTestPage();
});
