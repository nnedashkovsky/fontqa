/* Reference fonts: the studio's on a local server, the visitor's own anywhere. */

import { $, SAMPLE, esc, state } from "./base.js";
import { renderDownloads } from "./downloads.js";
import { call, engineReady } from "./engine.js";
import { loadFace, visible } from "./files.js";

/* ---------- references ---------- */
export async function setRefs(files) {
  state.refs = files;
  await Promise.all(files.filter((f) => f.ots === undefined).map(loadFace));
  await engineReady;
  const inv = await call("inventory", { role: "reference", files: files.map(({ path, buf }) => ({ path, buf })) });
  state.results.references = inv;
  renderRefs();
  renderDownloads();
}
function renderRefs() {
  const inv = state.results.references;
  $("#refs").innerHTML = state.refs.map((f) => {
    const facts = inv.files.find((x) => x.path === f.path) || {};
    const st = facts.style || {}, g = facts.glyphs || {};
    const latin = (g.scripts || {}).Latn || 0;
    return `<div class="ref">
      <div class="s" style="${f.face ? `font-family:'${f.face}',var(--mono)` : ""}">${esc(SAMPLE)}</div>
      <div class="m"><b>${esc(st.family || f.path)} ${esc(st.subfamily || "")}</b>${f.custom ? " · yours" : ""} · ${g.count ?? "?"} glyphs · ${g.cmap ?? "?"} codes · Latin ${latin}${f.ots !== "ok" ? ` · <span style="color:var(--warn)">rejected</span>` : ""}</div>
    </div>`;
  }).join("");
}
export async function loadServerFolder(url) {
  const list = await (await fetch(url.replace(/\/?$/, "/") + "__list.json")).json();
  const files = list.files.filter(visible);
  return Promise.all(files.map(async (f) => ({
    path: list.base + "/" + f,
    buf: await (await fetch(url.replace(/\/?$/, "/") + f.split("/").map(encodeURIComponent).join("/"))).arrayBuffer(),
  })));
}
