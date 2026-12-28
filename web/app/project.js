/* What is decided for a project: findings accepted, called false alarms or put on the list to fix, rules switched off,
   limits of its own. The core applies it (core/decisions.py); here it is kept, shown and saved.

   It lives in this browser under the name of the family, and as fontqa-decisions.json next to the fonts when it is saved:
   the file is read by itself with the folder it lies in, and by the terminal. */

import { $, baseName, esc, state } from "./base.js";
import { call } from "./engine.js";
import { runInspection } from "./inspection.js";
import { swapReport } from "./report.js";
import { load, save } from "./store.js";
import { toast } from "./toast.js";

export const FILE = "fontqa-decisions.json";
const KINDS = { accept: "Accepted", false: "False alarm", todo: "To fix" };
const keyOf = (name) => String(name || "untitled").trim().toLowerCase();
const today = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
let found = null;  // decisions that came with the files: {name, data}

/* a file of decisions among dropped files; it is not a font, so the rest of the page does not see it */
export async function takeDecisions(items) {
  const item = items.find((i) => baseName(i.path) === FILE);
  found = null;
  if (!item) return false;
  try { found = { name: item.path, data: JSON.parse(await item.file.text()) }; } catch (err) { found = { name: item.path, data: null }; }
  return true;
}

/* the project of the set that has just come: what was decided for it before, here or in the file beside the fonts */
export async function openProject(name) {
  const key = keyOf(name), mine = state.project && state.project.key === key ? state.project.decided : (await load("projects", key) || {}).decided;
  let out = await call("decisions", { mine });
  if (out.error) out = await call("decisions", {});
  const before = JSON.stringify(out.decided);
  if (found) {
    const both = found.data ? await call("decisions", { mine: out.decided, other: found.data }) : { error: "it is not JSON" };
    if (both.error) say(`${esc(found.name)} was not used: ${esc(both.error)}`, true);
    else out = both;
    found = null;
  }
  if (state.linked && !state.linked.seen.has(key)) {  // once: what is switched on again here stays on
    state.linked.seen.add(key);
    const both = await call("decisions", { mine: out.decided, other: { schema: out.decided.schema, off: state.linked.off, limits: state.linked.limits } });
    if (!both.error) out = both;
  }
  state.project = { key, name: name || "this set", decided: { ...out.decided, project: out.decided.project || name || "" } };
  const more = JSON.stringify(out.decided) !== before;
  if (more) await save("projects", key, { decided: state.project.decided });
  renderProject();
  return more;  // whether files or a link brought something
}

/* changes what is decided and keeps it: in this browser, and in the file beside the fonts once it has been saved there */
async function set(decided) {
  state.project.decided = decided;
  await save("projects", state.project.key, { decided });
  renderProject();
  if (state.beside?.granted) state.beside.write(FILE, (await call("decisions", { mine: decided })).text).catch(() => {});
}

/* ---------- from the report ---------- */
const PAST = { accept: "Accepted", false: "Called a false alarm", todo: "On the list to fix", off: "Switched off" };
export async function decide({ key, check, kind, note, look }) {
  const p = state.project;
  if (!p || !state.report) return false;
  const was = p.decided;
  if (kind === "off") {
    const title = state.lv.catalog.find((c) => c.id === check)?.title || check;
    await set({ ...was, off: [...was.off.filter((d) => d.check !== check), { check, why: note.trim(), on: today() }] });
    toast(`Switched off for this project: ${title}`, "Undo", async () => { await set(was); runInspection({ again: true }); });
    return runInspection({ look });
  }
  const out = await call("decide", { decided: was, key, kind, note, on: today() });
  await set(out.decided);
  redraw(out.report, look);
  const issue = out.report.issues.issues.find((i) => i.key === key);
  toast(`${kind ? PAST[kind] : "Taken back"}: ${issue ? issue.summary : ""}`, "Undo", async () => { await set(was); redraw(await call("settle", { decided: was })); });
  return true;
}
function redraw(report, look) {
  if (!report || !state.report) return;
  if (state.results.issues) state.results.issues = report.issues;  // else the fonts have changed since this report
  state.report = { ...state.report, ...report, xlsx: null };
  swapReport(state.report, look);
}

/* ---------- the list in "What to check" ---------- */
let msg = 0;
function say(html, bad) {
  $("#dec-msg").innerHTML = bad ? `<span style="color:var(--warn)">${html}</span>` : html;
  clearTimeout(msg);
  if (!bad) msg = setTimeout(() => { $("#dec-msg").textContent = ""; }, 4000);
}
export function renderProject() {
  const p = state.project, d = p && p.decided;
  $("#decided").hidden = !p;
  if (!p) return;
  const settled = d.decisions.filter((x) => x.decision !== "todo").length, todo = d.decisions.length - settled, own = Object.keys(d.limits).length;
  const parts = [settled && `${settled} settled`, todo && `${todo} to fix`, d.off.length && `${d.off.length} rule${d.off.length > 1 ? "s" : ""} off`, own && `${own} limit${own > 1 ? "s" : ""}`].filter(Boolean);
  $("#dec-count").textContent = `· ${p.name}${parts.length ? ` · ${parts.join(", ")}` : ""}`;
  const row = (head, text, small, button) => `<div class="own-item"><b>${head}</b><span>${text}${small ? ` <small class="muted">${small}</small>` : ""}</span>${button}</div>`;
  $("#dec-list").innerHTML = d.decisions.map((x, i) => row(KINDS[x.decision], esc(x.summary || x.check), esc([Object.keys(x.seen).slice(0, 3).join(", ") + (Object.keys(x.seen).length > 3 ? " …" : ""), x.on, x.note].filter(Boolean).join(" · ")),
    `<button type="button" data-drop="${i}">Take back</button>`)).join("") +
    d.off.map((x, i) => row("Switched off", esc(state.lv.catalog.find((c) => c.id === x.check)?.title || x.check), esc([x.on, x.why].filter(Boolean).join(" · ")), `<button type="button" data-on="${i}">Switch on</button>`)).join("");
  $("#dec-limits").innerHTML = Object.entries(state.lv.limits).map(([check, x]) => `<label class="own-limit"><span>${esc(x.says)}</span>
    <input type="number" data-limit="${esc(check)}" min="${x.low}" max="${x.high}" step="any" placeholder="${x.usual}" value="${d.limits[check] ?? ""}"><small class="muted">${esc(x.unit)}, usually ${x.usual}</small></label>`).join("");
  const quick = $("#insp-decisions");
  if (quick) quick.hidden = !(d.decisions.length || d.off.length || own);
}
$("#dec-list").onclick = async (e) => {
  const b = e.target.closest("button"), d = state.project.decided;
  if (!b) return;
  if (b.dataset.drop) {
    await set({ ...d, decisions: d.decisions.filter((_, i) => i !== +b.dataset.drop) });
    if (state.report) redraw(await call("settle", { decided: state.project.decided }));
  } else {
    await set({ ...d, off: d.off.filter((_, i) => i !== +b.dataset.on) });
    if (state.report) runInspection({ again: true });
  }
};
$("#dec-limits").onchange = async (e) => {
  const check = e.target.dataset.limit, value = parseFloat(e.target.value), limits = { ...state.project.decided.limits };
  delete limits[check];
  if (Number.isFinite(value)) limits[check] = value;
  const out = await call("decisions", { mine: { ...state.project.decided, limits } });
  await set(out.decided);
  if (state.report) runInspection({ again: true });
};

/* ---------- the file ---------- */
export async function saveDecisions() {
  if (!state.project) return;
  const { text } = await call("decisions", { mine: state.project.decided });
  const into = await state.beside?.write(FILE, text).catch(() => null);  // the folder the fonts come from, when it may be written to (watch.js)
  if (!into) {
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([text], { type: "application/json" })), download: FILE });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  toast(into ? `Saved into ${into}; what you decide from now on is written there too` : `Saved ${FILE}: put it next to the fonts, it is read with them`);
}
$("#dec-save").onclick = saveDecisions;
$("#dec-load").onclick = () => $("#dec-in").click();
$("#dec-in").onchange = async () => {
  const file = $("#dec-in").files[0];
  $("#dec-in").value = "";
  if (!file) return;
  let out;
  try { out = await call("decisions", { mine: state.project.decided, other: JSON.parse(await file.text()) }); } catch (err) { out = { error: "it is not JSON" }; }
  if (out.error) return say(`${esc(file.name)} was not used: ${esc(out.error)}`, true);
  await set(out.decided);
  say(`${esc(file.name)} read`);
  if (state.report) runInspection({ again: true });
};
