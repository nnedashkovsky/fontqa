/* The report in its frame, the tabs, and the files to download. */

import { $, esc, state } from "./base.js";
import { call } from "./engine.js";
import { showOnBench } from "./testpage.js";
import { postTheme } from "./theme.js";

/* ---------- report view: a tab of its own, as tall as the report ---------- */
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
}
export function resetReportView() {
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
  const f = [$("#report-frame"), $("#changes-frame")].find((x) => x && x.contentWindow === e.source);
  if (!f || !e.data || typeof e.data !== "object") return;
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

function slug(s) { return String(s || "fonts").replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, ""); }

export function renderInspection(out) {
  const r = out.issues;
  const base = `${slug(r.title)}-${r.date}${r.scope && r.scope.partial ? "-partial" : ""}`;
  $("#insp-result").innerHTML = `
    <div class="insp-dl">
      <button class="btn" data-get="html" title="${esc(base)}-report.html">report.html</button>
      <button class="btn" data-get="xlsx" title="${esc(base)}-report.xlsx">report.xlsx</button>
      <button class="btn" data-get="json" title="${esc(base)}-issues.json">issues.json</button>
    </div>
    ${(out.pages || []).length ? `<details class="insp-att"><summary>Attachments · ${out.pages.length}</summary><div class="insp-dl">` +
      out.pages.map((n) => `<button class="btn" data-page="${esc(n)}">${esc(n)}</button>`).join("") + `</div></details>` : ""}
    ${r.errors.length ? `<p class="note">${r.errors.length} check${r.errors.length > 1 ? "s" : ""} stopped with an error; the report names them under Scope.</p>` : ""}`;
  // allow-scripts only: the report is the file that gets downloaded and must not reach this page;
  // popups let its "rule" links open in a new tab, and the page and the report talk by messages
  $("#report-view").innerHTML = `<iframe id="report-frame" title="Inspection report" sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox" allow="clipboard-write"></iframe>`;
  const frame = $("#report-frame");
  frame.onload = () => postTheme();
  frame.srcdoc = out.html;
  $("#tabs").hidden = false;
  $("#report-view").hidden = false;
  document.body.classList.add("has-report");
  $("#setup").open = false;  // the choice stays one click away, the report comes up
  showTab("report");
  $("#tab-new").onclick = () => {
    const url = URL.createObjectURL(new Blob([out.html], { type: "text/html" }));
    window.open(url, "_blank");
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  };
  $("#insp-result").onclick = async (e) => {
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
