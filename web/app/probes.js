/* Developer: Font Bakery, Hyperglot and HarfBuzz on single files, and the comparison with a terminal run. */

import { $, esc, state } from "./base.js";
import { renderDownloads } from "./downloads.js";
import { call } from "./engine.js";

/* ---------- probes ---------- */
const sfnt = () => state.target.filter((f) => /\.(otf|ttf)$/i.test(f.path));
export function renderProbeFiles() {
  const sel = $("#probe-files");
  const files = sfnt();
  const seenFam = new Set();
  const inv = state.results.inventory;
  const famOf = (p) => ((inv.files.find((f) => f.path === p) || {}).style || {}).family;
  const pre = new Set();
  for (const f of files) {
    const fam = famOf(f.path);
    if (!seenFam.has(fam) && pre.size < 3) { seenFam.add(fam); pre.add(f.path); }
  }
  sel.innerHTML = files.map((f) => `<option value="${esc(f.path)}"${pre.has(f.path) ? " selected" : ""}>${esc(f.path)}</option>`).join("");
  document.querySelectorAll("[data-probe]").forEach((b) => (b.disabled = !files.length));
}
const selectedProbeFiles = () => [...$("#probe-files").selectedOptions].map((o) => o.value);

export async function runProbe(kind, paths) {
  const box = $("#p-" + kind);
  const out = box.querySelector(".r");
  const btn = box.querySelector("button");
  btn.disabled = true;
  out.innerHTML = "running…";
  const t0 = performance.now();
  try {
    let res;
    if (kind === "shape") {
      res = await call("shape", { role: "target", paths: sfnt().map((f) => f.path) });
      state.results.shape = res;
      out.innerHTML = `<span class="ok">ok</span> · ${res.files.length} files × ${res.strings.length} strings · ${((performance.now() - t0) / 1000).toFixed(1)} s`;
    } else {
      paths = paths || selectedProbeFiles();
      if (!paths.length) { out.innerHTML = `<span class="bad">select files first</span>`; return; }
      const { setup, result } = await call("probe", { tool: kind, role: "target", paths });
      const secs = ((performance.now() - t0) / 1000).toFixed(1);
      const log = `<details><summary>setup log</summary><pre>${esc(setup.log.join("\n"))}</pre></details>`;
      if (!result) { out.innerHTML = `<span class="bad">could not start</span> · ${secs} s${log}`; return; }
      state.results[kind] = result;
      if (kind === "hyperglot") {
        out.innerHTML = `<span class="ok">ok</span> · ${result.files.map((f) => `${esc(f.path)}: <b>${f.count ?? "error"}</b>`).join(" · ")} · ${secs} s${log}`;
      } else {
        out.innerHTML = `<span class="ok">ok</span> · ${Object.entries(result.counts).map(([k, v]) => `${k} <b>${v}</b>`).join(" · ")} · stubbed: ${esc(result.stubbed.join(", ") || "none")} · ${secs} s${log}`;
      }
    }
    renderDownloads();
    return res;
  } catch (err) {
    out.innerHTML = `<span class="bad">failed</span>: ${esc(err.message)}`;
  } finally {
    btn.disabled = false;
  }
}
document.querySelectorAll("[data-probe]").forEach((b) => (b.onclick = () => runProbe(b.dataset.probe)));

/* ---------- compare with terminal ---------- */
function kindOf(obj) {
  if (/^(fontqa|trol-checker)\/issues/.test(String(obj.schema || ""))) return "issues";
  if (obj.families && obj.files) return "inventory";
  if (obj.strings) return "shape";
  if (obj.profile) return "fontbakery";
  if ("hyperglot" in obj) return "hyperglot";
  return null;
}
export async function compareWith(obj, name) {
  const kind = kindOf(obj);
  let mine = state.results[kind];
  if (mine && kind === "inventory") {
    // fields the page adds on top of the core result; the terminal has no browser
    const { cache, elapsed_ms, browser_load, ...core } = mine;
    mine = core;
  }
  const el = document.createElement("div");
  el.className = "cmp";
  $("#cmp").prepend(el);
  if (!kind) { el.innerHTML = `<div class="t bad">${esc(name)}: not a Font QA result</div>`; return; }
  if (!mine) { el.innerHTML = `<div class="t"><span class="bad">${esc(name)}</span>: run ${kind} in the browser first</div>`; return; }
  const res = await call("compare", { a: obj, b: mine });
  el.innerHTML = `<div class="t">${esc(kind)} · ${esc(name)}: ${res.same ? `<span class="ok">same as terminal</span>` : `<span class="bad">${res.differences} differences</span>`}</div>` +
    (res.same ? "" : `<table class="diff"><tr><td style="width:40%">where</td><td>terminal</td><td>browser</td></tr>${res.diffs.slice(0, 40).map((d) =>
      `<tr><td>${esc(d.at)}</td><td>${esc(JSON.stringify(d.a))}</td><td>${esc(JSON.stringify(d.b))}</td></tr>`).join("")}</table>`);
  return res;
}
export async function compareUrl(url) {
  return compareWith(await (await fetch(url)).json(), url.split("/").pop());
}
