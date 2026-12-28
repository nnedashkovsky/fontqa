/* The builds of a project kept in this browser: the list in the Changes tab, and the way of one glyph or one kerning pair
   through all of them. The engine keeps them (worker.js); a build is measured when nobody asks the engine anything. */

import { $, baseName, esc, state } from "./base.js";
import { compareWithBuild } from "./changes.js";
import { call, idle } from "./engine.js";
import { toast } from "./toast.js";

const FIRST = 8;  // rows shown at once
let turn = 0, all = false;

/* after an inspection: the build is in the list, and is measured font by font */
export async function checked() {
  const mine = ++turn, project = state.project?.key;
  await renderBuilds();
  if (!project || state.left.size) return;
  try {
    await idle();
    for (const path of mine === turn ? await call("worth", {}) : []) {
      if (mine !== turn) return;
      await call("measure", { path });
      await idle(200);
    }
    if (mine !== turn) return;
    const paths = state.target.map((f) => f.path), facts = state.results.inventory.files;
    if ((await call("worth", {})).length && await call("remember", { project, paths, facts })) await renderBuilds();
  } catch (err) { /* the build stays in the list without measurements */ }
}
/* a new set, or none: what was going to be measured is not there any more */
export function leaveBuilds() { turn++; all = false; }

export async function renderBuilds() {
  const project = state.project?.key;
  if (!project || !state.results.inventory) { $("#builds").hidden = true; return; }
  const { builds, now, stood } = await call("builds", { project, facts: state.results.inventory.files });
  if (state.project?.key !== project) return;
  $("#builds").hidden = !builds.length;
  const measured = builds.filter((b) => b.snap).length, rows = [...builds].reverse();
  $("#bl-n").textContent = `· ${state.project.name} · ${builds.length}`;
  $("#bl-find").hidden = measured < 2;
  $("#builds").dataset.measured = measured;
  $("#bl-list").innerHTML = (all ? rows : rows.slice(0, FIRST)).map((b) => {
    const c = b.counts, f = b.since, here = b.id === now;
    const some = (paths) => `${paths.slice(0, 3).map(baseName).join(", ")}${paths.length > 3 ? ` and ${paths.length - 3} more` : ""}`;
    const files = f ? ["changed", "added", "gone"].filter((k) => f[k].length).map((k) => `${k}: ${some(f[k])}`).join("; ") : "";
    const about = [b.versions.slice(0, 2).join(", "), `${b.files} file${b.files === 1 ? "" : "s"}`, files, b.partial && "a part of the checks"].filter(Boolean).join(" · ");
    const found = [c.fix && `<b class="fix">${c.fix}</b> to fix`, c.confirm && `<b class="confirm">${c.confirm}</b> to confirm`, c.settled && `${c.settled} settled`].filter(Boolean).join(" · ") || "nothing to fix";
    const can = b.snap || b.id === stood;
    return `<div class="bl-row${here ? " here" : ""}"><b>${esc(b.when)}</b><span>${esc(about)}</span><span class="bl-c">${found}</span>
      ${here ? `<i>on the page now</i>` : `<button type="button" class="btn" data-with="${esc(b.id)}"${can ? "" : ` disabled title="This build was not measured, and its fonts are not here any more"`}>Compare</button>`}
      <button type="button" class="bl-x" data-forget="${esc(b.id)}" title="Forget this build" aria-label="Forget the build of ${esc(b.when)}">×</button></div>`;
  }).join("");
  $("#bl-more").hidden = all || rows.length <= FIRST;
  $("#bl-more").textContent = `Show all ${rows.length}`;
  $("#bl-forget").textContent = "Forget them all";
  delete $("#bl-forget").dataset.sure;
}
$("#bl-more").onclick = () => { all = true; renderBuilds(); };
$("#bl-list").onclick = async (e) => {
  const b = e.target.closest("button");
  if (b?.dataset.with) compareWithBuild(b.dataset.with);
  if (b?.dataset.forget) { await call("forget", { project: state.project.key, id: b.dataset.forget }); renderBuilds(); }
};
$("#bl-forget").onclick = async (e) => {
  if (!e.target.dataset.sure) {  // there is no way back, so it takes two clicks
    e.target.dataset.sure = "1";
    e.target.textContent = "Really forget them all?";
    setTimeout(() => { if (e.target.dataset.sure) { delete e.target.dataset.sure; e.target.textContent = "Forget them all"; } }, 5000);
    return;
  }
  await call("forget", { project: state.project.key });
  toast(`The builds of ${state.project.name} are forgotten`);
  renderBuilds();
};

/* ---------- one glyph through all builds ---------- */
$("#bl-find").onsubmit = async (e) => {
  e.preventDefault();
  const text = $("#bl-q").value.trim(), out = $("#bl-found");
  if (!text) { out.innerHTML = ""; return; }
  out.innerHTML = `<p class="muted">looking…</p>`;
  let r;
  try { r = await call("track", { project: state.project.key, text }); } catch (err) { r = { error: String(err.message).trim().split("\n").pop() }; }
  if (r.error) { out.innerHTML = `<p class="note">${esc(r.error[0].toUpperCase() + r.error.slice(1))}</p>`; return; }
  if (!r.found.length) {
    out.innerHTML = `<p>${r.known ? `<b>${esc(text)}</b> is the same in all ${r.builds} builds.` : `<b>${esc(text)}</b> is in none of the ${r.builds} builds.`}</p>`;
    return;
  }
  const builds = new Map();  // newest first; styles that changed alike stand together
  for (const x of [...r.found].reverse()) {
    if (!builds.has(x.build)) builds.set(x.build, new Map());
    const said = builds.get(x.build);
    said.set(x.said, [x.style, ...(said.get(x.said) || [])]);
  }
  out.innerHTML = [...builds].map(([build, said]) => `<div class="bl-step"><b>${esc(build)}</b><div>${[...said].map(([what, styles]) =>
    `<div>${esc(what)} <span class="muted">${esc(styles.slice(0, 6).join(", "))}${styles.length > 6 ? ` and ${styles.length - 6} more` : ""}</span></div>`).join("")}</div></div>`).join("");
};
