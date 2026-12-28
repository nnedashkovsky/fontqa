/* The worker with the Python core: calls to it, what it says while it works. */

import { $, state } from "./base.js";

/* ---------- worker ---------- */
const worker = new Worker(new URL("../worker.js", import.meta.url));
let seq = 0;
const pending = new Map();
let markReady;
export const engineReady = new Promise((r) => (markReady = r));

worker.onmessage = (e) => {
  const m = e.data;
  if (m.type === "status") return engine(m.text + "…");
  if (m.type === "progress") return progress(m.n + 1, m.total, m.path);
  if (m.type === "stage") { state.stage = m.text; $("#insp-state").textContent = "running · " + m.text; return; }
  if (m.type === "fatal") return engine("Engine failed: " + m.error, true);
  if (m.type === "ready") {
    state.env = m.env;
    state.readyLine = `<b>ready</b> · core ${m.env.core} · Pyodide ${m.env.pyodide} · Python ${m.env.python} · fontTools ${m.env.fontTools} · HarfBuzz ${m.env.harfbuzz} · started in ${(m.env.boot_ms / 1000).toFixed(1)} s`;
    engine(state.readyLine, false, true);
    markReady();
    return;
  }
  const p = pending.get(m.id);
  if (!p) return;
  pending.delete(m.id);
  if (!pending.size) engine(state.readyLine, false, true);
  m.ok ? p.resolve(m.result) : p.reject(new Error(m.error));
};
export function call(cmd, args) {
  return new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, { resolve, reject });
    worker.postMessage({ id, cmd, ...args });
  });
}
/* true once nobody has asked anything for a moment: work that can wait goes then */
export async function idle(ms = 1200) {
  for (let quiet = 0; quiet < ms; quiet += 200) {
    await new Promise((r) => setTimeout(r, 200));
    if (pending.size || state.busy) quiet = -200;
  }
}
export function engine(text, err, html) {
  const el = $("#engine");
  el.classList.toggle("err", !!err);
  if (html) el.innerHTML = text; else el.textContent = text;
}
/* what the last inspection said stands in the title of the tab: the page is often behind a font editor */
let said = "";
export function headline(text) {
  if (text !== undefined) said = text;
  document.title = said ? `${said} · Font QA` : "Font QA";
}
// the files done so far, the time left (estimated once a tenth is done) and the share in the tab title
export function progress(n, total, path) {
  const el = $("#progress");
  if (!total) { el.hidden = true; headline(); return; }
  el.hidden = n >= total;
  el.querySelector("i").style.width = (100 * n / total) + "%";
  el.querySelector(".bar").setAttribute("aria-valuenow", Math.round(100 * n / total));
  let eta = "";
  if (state.runStart && n / total >= 0.1 && n < total) {
    const left = Math.round(((performance.now() - state.runStart) / 1000) * (total - n) / n);
    if (left >= 3) eta = ` · about ${left >= 90 ? Math.round(left / 60) + " min" : left + " s"} left`;
  }
  el.querySelector("span").textContent = `${Math.min(total, Math.floor(n))} / ${total}${eta} · ${path || ""}`;
  if (n >= total) headline(); else document.title = `${Math.round(100 * n / total)} % · Font QA`;
}
