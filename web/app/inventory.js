/* The Inventory tab: families, styles, files, and the raw facts of one file. */

import { $, SAMPLE, esc, state } from "./base.js";
import { removeFromTarget } from "./target.js";

export function renderInventory() {
  const inv = state.results.inventory;
  const s = inv.summary;
  const byPath = Object.fromEntries(state.target.map((f) => [f.path, f]));
  const rejected = state.target.filter((f) => f.ots !== "ok");
  $("#t-files").textContent = s.files;
  $("#t-fams").textContent = s.families;
  $("#t-mb").textContent = (s.bytes / 1048576).toFixed(1);
  $("#t-err").textContent = s.errors; $("#t-err").classList.toggle("bad", s.errors > 0);
  $("#t-ots").textContent = rejected.length; $("#t-ots").classList.toggle("bad", rejected.length > 0);

  const kv = (o) => Object.entries(o).map(([k, v]) => `${k} ${v}`).join(" · ");
  let html = `<div class="fam-h" style="margin-top:14px"><span class="m">${kv(s.formats)} &nbsp;|&nbsp; ${kv(s.lineages)} &nbsp;|&nbsp; ${s.variable} variable · read in ${(inv.elapsed_ms / 1000).toFixed(1)} s · cache: ${inv.cache.hits} hit, ${inv.cache.stored} new</span></div>`;

  for (const fam of inv.families) {
    const sets = Object.entries(fam.glyph_sets).map(([fmt, v]) => `${fmt} ${v.map((g) => g[0] + "/" + g[1]).join(", ")}`).join(" · ");
    html += `<div class="fam"><div class="fam-h"><span class="n">${esc(fam.family)}</span>
      <span class="m">${fam.styles.length} styles · ${esc(kv(fam.formats))} · ${esc(kv(fam.lineages))} · glyphs/codes ${esc(sets)}</span></div><div class="rows">`;
    for (const st of fam.styles) {
      const face = st.files.map((x) => byPath[x.path]).find((f) => f && f.face);
      const chips = st.files.map((x) => {
        const f = byPath[x.path];
        const bad = f && f.ots !== "ok";
        return `<button class="chip${bad ? " bad" : ""}" data-path="${esc(x.path)}" title="${esc(x.path)}${bad ? "\nBrowser rejected: " + esc(f.ots) : ""}">${esc(x.lineage || "—")} ${esc(x.format)}</button>`;
      }).join("");
      html += `<div class="row">
        <div class="sample${face ? "" : " none"}" style="${face ? `font-family:'${face.face}',var(--mono)` : ""}">${face ? esc(SAMPLE) : "no file of this style loads in the browser"}</div>
        <div class="meta"><b>${esc(st.subfamily)}</b><br>${st.weight_class ?? "?"}${st.italic ? " · italic" : ""}${st.variable ? " · variable" : ""}</div>
        <div class="chips">${chips}</div>
        ${st.duplicates.length ? `<div class="note" style="grid-column:1/-1">Same style twice in ${esc(st.duplicates.join(", "))}</div>` : ""}
      </div>`;
    }
    html += `</div></div>`;
  }
  const errs = inv.files.filter((f) => f.error);
  if (errs.length) {
    html += `<div class="fam"><div class="fam-h"><span class="n" style="color:var(--warn)">Unreadable</span></div>` +
      errs.map((f) => `<div class="note">${esc(f.path)} — ${esc(f.error)}</div>`).join("") + `</div>`;
  }
  $("#inventory").innerHTML = html;
}

$("#inventory").addEventListener("click", (e) => {
  const chip = e.target.closest("[data-path]");
  if (!chip) return;
  const facts = state.results.inventory.files.find((f) => f.path === chip.dataset.path);
  const f = state.target.find((x) => x.path === chip.dataset.path);
  showDrawer(chip.dataset.path, { browser_load: f && f.ots, ...facts });
  $("#dr-out").onclick = () => { closeDrawer(); removeFromTarget(chip.dataset.path); };
});
function showDrawer(title, obj) {
  $("#dr-title").textContent = title;
  $("#dr-body").textContent = JSON.stringify(obj, null, 1);
  drawerFrom = document.activeElement;
  $("#drawer").hidden = false;
  $("#dr-close").focus();
}
let drawerFrom = null;
function closeDrawer() {
  $("#drawer").hidden = true;
  if (drawerFrom && drawerFrom.isConnected) drawerFrom.focus();
}
$("#dr-close").onclick = closeDrawer;
$("#drawer").addEventListener("keydown", (e) => { if (e.key === "Escape") closeDrawer(); });
