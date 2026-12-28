/* The report in its frame, the tabs, and the files to download. */

import { $, esc, state } from "./base.js";
import { compareWithBuild } from "./changes.js";
import { call } from "./engine.js";
import { decide, renderProject, saveDecisions } from "./project.js";
import { showOnBench } from "./testpage.js";
import { postTheme } from "./theme.js";
import { toast } from "./toast.js";

/* ---------- report view: a tab of its own, as tall as the report ---------- */
const listeners = [];
export const onTab = (fn) => { listeners.push(fn); };
export function showTab(name) {
  state.tab = name;
  $("#tab-new").hidden = name === "changes";  // it opens the report; the comparison has a file of its own
  $("#tabs").querySelectorAll("[data-tab]").forEach((b) => {
    const on = b.dataset.tab === name;
    b.classList.toggle("on", on);
    b.setAttribute("aria-selected", on);
    b.tabIndex = on ? 0 : -1;
  });
  for (const [id, tab] of [["#report-view", "report"], ["#inventory", "inventory"], ["#testpage", "testpage"], ["#changes", "changes"]]) {
    $(id).classList.toggle("tab-off", name !== tab);
  }
  listeners.forEach((fn) => fn(name));
}
export function resetReportView() {
  state.report = null;
  $("#tabs").hidden = true;
  $("#report-view").hidden = true;
  $("#report-view").innerHTML = "";
  document.body.classList.remove("has-report");
  for (const id of ["#report-view", "#inventory", "#testpage", "#changes"]) $(id).classList.remove("tab-off");
}
$("#tabs").addEventListener("click", (e) => {
  const b = e.target.closest("[data-tab]");
  if (b) showTab(b.dataset.tab);
});
$("#tabs").addEventListener("keydown", (e) => {
  const all = [...$("#tabs").querySelectorAll("[data-tab]")], k = all.indexOf(document.activeElement);
  const to = { ArrowRight: k + 1, ArrowLeft: k - 1, Home: 0, End: all.length - 1 }[e.key];
  if (k < 0 || to === undefined) return;
  e.preventDefault();
  const b = all[(to + all.length) % all.length];
  showTab(b.dataset.tab);
  b.focus();
});
// messages from the report: its height, and where a link inside it wants the page to scroll
window.addEventListener("message", (e) => {
  const f = [$("#report-frame"), $("#report-next"), $("#changes-frame")].find((x) => x && x.contentWindow === e.source);
  if (!f || !e.data || typeof e.data !== "object") return;
  if (f.id === "report-frame" && e.data.fontqa === "decide") {
    const { key, check, kind, note, state: look } = e.data;
    if ([key, check, note].every((x) => typeof x === "string") && [null, "accept", "false", "todo", "off"].includes(kind)) {
      decide({ key, check, kind, note: note.slice(0, 500), look }).catch((err) => { f.contentWindow.postMessage({ fontqa: "undecided" }, "*"); toast(String(err.message).trim().split("\n").pop()); });
    }
  }
  if (f.id === "report-frame" && e.data.fontqa === "changes" && state.report?.before) { showTab("changes"); compareWithBuild(state.report.before); }
  if (f.id === "report-frame" && e.data.fontqa === "state" && asked) asked(e.data.state);
  if (f.id === "report-next" && e.data.fontqa === "restored") arrive(f, e.data.y);
  if (e.data.fontqa === "height" && Number.isFinite(e.data.h)) f.style.height = Math.max(420, Math.ceil(e.data.h) + 2) + "px";
  if (e.data.fontqa === "show" && Number.isFinite(e.data.top) && Number.isFinite(e.data.bottom)) {  // scroll only as far as needed
    const at = f.getBoundingClientRect().top, top = at + e.data.top - 60, bottom = at + e.data.bottom + 60;
    if (top < 0) window.scrollBy({ top });
    else if (bottom > window.innerHeight) window.scrollBy({ top: bottom - window.innerHeight });
  }
  if (e.data.fontqa === "bench") {  // "Show on the test page"
    const { id, check, text, file } = e.data;
    if ([id, check, text, file].every((x) => typeof x === "string")) showOnBench({ id, check, text: text.slice(0, 20000), file });
  }
  if (e.data.fontqa === "goto" && Number.isFinite(e.data.y)) {
    window.scrollTo({ top: f.getBoundingClientRect().top + window.scrollY + e.data.y - 12, behavior: "smooth" });
  }
});

/* a finding named on the test page: back to the report, with that finding open */
export function openFinding(id) {
  showTab("report");
  $("#report-frame").contentWindow.postMessage({ fontqa: "open", id }, "*");
}

/* ---------- the same set again: after a decision, after an export ---------- */
// the new report is drawn out of sight, opened where the old one was open, and takes its place in one step
let asked = null, coming = null;  // coming: how the old one looked, while the new one is on its way
const lookOf = (frame) => new Promise((done) => {
  asked = (x) => { asked = null; done(x); };
  frame.contentWindow.postMessage({ fontqa: "state?" }, "*");
  setTimeout(() => asked && asked(null), 600);
});
const newFrame = (id) => {
  // allow-scripts only: the report is the file that gets downloaded and must not reach this page;
  // popups let its "rule" links open in a new tab, and the page and the report talk by messages
  const frame = Object.assign(document.createElement("iframe"), { id, title: "Inspection report", allow: "clipboard-write" });
  frame.setAttribute("sandbox", "allow-scripts allow-popups allow-popups-to-escape-sandbox");
  return frame;
};
const greet = (frame) => { postTheme(); if (state.project) frame.contentWindow.postMessage({ fontqa: "decisions", changes: !!state.report?.before }, "*"); };
export async function swapReport(out, look) {
  const old = $("#report-frame");
  if (!old) return;
  look = look || await lookOf(old);
  $("#report-next")?.remove();
  coming = look;
  const frame = newFrame("report-next"), here = () => $("#report-next") === frame;
  frame.onload = () => {
    greet(frame);
    if (look) frame.contentWindow.postMessage({ fontqa: "restore", state: look }, "*");
    setTimeout(() => { if (here()) arrive(frame, null); }, look ? 3000 : 0);  // whatever happens in there, the new report comes up
  };
  frame.srcdoc = out.html;
  $("#report-view").append(frame);
}
/* the finding the reader was at stays where it was on the screen */
function arrive(frame, y) {
  const old = $("#report-frame"), focus = document.activeElement === old, seen = Number.isFinite(coming?.y) && Number.isFinite(y);
  const was = old.getBoundingClientRect().top + (seen ? coming.y : 0);
  old.remove();
  frame.id = "report-frame";
  coming = null;
  if (seen && !$("#report-view").classList.contains("tab-off")) window.scrollBy({ top: frame.getBoundingClientRect().top + y - was, behavior: "instant" });
  if (focus) frame.focus({ preventScroll: true });
}

function slug(s) { return String(s || "fonts").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, ""); }

export function renderInspection(out, look, again) {
  const r = out.issues;
  const base = `${slug(r.title)}-${r.date}${r.scope && r.scope.partial ? "-partial" : ""}`;
  $("#insp-result").innerHTML = `
    <div class="insp-dl">
      <button class="btn" data-get="html" title="${esc(base)}-report.html">report.html</button>
      <button class="btn" data-get="xlsx" title="${esc(base)}-report.xlsx">report.xlsx</button>
      <button class="btn" data-get="json" title="${esc(base)}-issues.json">issues.json</button>
      <button class="btn" id="insp-decisions" title="What was decided about the findings, for the folder of the fonts" hidden>decisions.json</button>
    </div>
    ${(out.pages || []).length ? `<details class="insp-att"><summary>Attachments · ${out.pages.length}</summary><div class="insp-dl">` +
      out.pages.map((n) => `<button class="btn" data-page="${esc(n)}">${esc(n)}</button>`).join("") + `</div></details>` : ""}
    ${r.errors.length ? `<p class="note">${r.errors.length} check${r.errors.length > 1 ? "s" : ""} stopped with an error; the report names them under Scope.</p>` : ""}`;
  renderProject();
  document.dispatchEvent(new CustomEvent("fontqa:report"));
  if (again && $("#report-frame")) swapReport(out, look);
  else {
    const frame = newFrame("report-frame");
    frame.onload = () => greet(frame);
    frame.srcdoc = out.html;
    $("#report-view").replaceChildren(frame);
    $("#tabs").hidden = false;
    $("#report-view").hidden = false;
    document.body.classList.add("has-report");
    $("#setup").open = false;  // the choice stays one click away, the report comes up
    showTab("report");
  }
  $("#tab-new").onclick = () => {
    out = state.report;  // a decision may have changed it
    const url = URL.createObjectURL(new Blob([out.html], { type: "text/html" }));
    window.open(url, "_blank");
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  };
  $("#insp-result").onclick = async (e) => {
    out = state.report;
    if (e.target.closest("#insp-decisions")) return saveDecisions();
    const pg = e.target.closest("[data-page]");
    if (pg) {
      const name = pg.dataset.page;
      if (!out.built) out.built = {};
      if (!out.built[name]) {  // built on the first click, not at every check
        const label = pg.textContent;
        pg.disabled = true;
        pg.textContent = "building…";
        try {
          out.built[name] = (await call("page", { name, paths: state.target.map((f) => f.path), facts: state.results.inventory.files,
            refs: state.refs.filter((f) => f.custom).map((f) => f.path), title: out.issues.title, issues: out.issues })).html;
        } catch (err) { pg.textContent = "failed"; setTimeout(() => { pg.textContent = label; pg.disabled = false; }, 2000); return; }
        pg.textContent = label;
        pg.disabled = false;
      }
      const url = URL.createObjectURL(new Blob([out.built[name]], { type: "text/html" }));
      if (e.altKey) { window.open(url, "_blank"); return; }
      const a = Object.assign(document.createElement("a"), { href: url, download: pg.dataset.page });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      return;
    }
    const b = e.target.closest("[data-get]");
    if (!b) return;
    const kind = b.dataset.get;
    let blob;
    if (kind === "xlsx") {
      if (!out.xlsx) {  // built on the first request: openpyxl is installed then, not at every check
        const label = b.textContent;
        b.disabled = true;
        b.textContent = "building…";
        try { out.xlsx = (await call("xlsx", { issues: out.issues })).xlsx; }
        catch (err) { b.textContent = "failed"; setTimeout(() => { b.textContent = label; }, 2000); b.disabled = false; return; }
        b.textContent = label;
        b.disabled = false;
      }
      const bin = Uint8Array.from(atob(out.xlsx), (c) => c.charCodeAt(0));
      blob = new Blob([bin], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
    } else if (kind === "json") {
      blob = new Blob([JSON.stringify(out.issues, null, 1)], { type: "application/json" });
    } else {
      blob = new Blob([out.html], { type: "text/html" });
    }
    const url = URL.createObjectURL(blob);
    const a = Object.assign(document.createElement("a"), { href: url, download: `${base}-${kind === "json" ? "issues.json" : "report." + kind}` });
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
}
