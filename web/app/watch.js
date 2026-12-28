/* Watching the folder the fonts come from: after an export the changed files are read and checked again by themselves.

   A browser gives handles of what was dropped or picked only in Chrome and its relatives; elsewhere the folder is dropped
   again, and only what changed in it is read (target.js). A look goes over the names, sizes and times of the files. An
   exporter writes one file after another, so a change counts when two looks in a row agree; a file that vanishes is given
   a few seconds to come back, for some exporters delete the old one first. */

import { $, FONT_RE, baseName, state } from "./base.js";
import { isPart, readAll, visible } from "./files.js";
import { load, save } from "./store.js";
import { setTarget } from "./target.js";
import { toast } from "./toast.js";

// milliseconds: between looks, between looks where the browser tells of changes itself, until a change is over, until a file is gone
export const watcher = { every: 1500, told: 10000, settle: 600, patience: 5000, count: 0 };  // the tests make them short and count
let roots = [], seen = new Map(), alive = false, busy = false, timer = 0, eyes = null;

export const canWatch = () => "showDirectoryPicker" in window || "getAsFileSystemHandle" in DataTransferItem.prototype;
const wanted = () => { try { return localStorage.getItem("fontqa:watch") !== "0"; } catch (e) { return true; } };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const stamp = (file) => `${file.size}|${file.lastModified}`;
const gone = (err) => err.name === "NotFoundError";

/* every file under the handles as {path, file}, by the paths a drop gives them */
async function itemsOf(handles, wants = () => true) {
  const out = [];
  async function walk(handle, prefix) {
    try {
      if (handle.kind === "directory") {
        for await (const child of handle.values()) if (!child.name.startsWith(".")) await walk(child, prefix + handle.name + "/");
      } else if (wants(prefix + handle.name)) out.push({ file: await handle.getFile(), path: prefix + handle.name });
    } catch (err) { if (!gone(err) || !prefix) throw err; }  // gone between the list and the look; the folder itself is another matter
  }
  for (const handle of handles) await walk(handle, "");
  return out;
}
const look = async () => new Map((await itemsOf(roots, visible)).map((i) => [i.path, { file: i.file, stamp: stamp(i.file) }]));
const differ = (a, b) => [...new Set([...a.keys(), ...b.keys()])].filter((p) => a.get(p)?.stamp !== b.get(p)?.stamp);

/* begins to watch what the present set was read from (`items`); without handles there is nothing to watch */
export function watch(handles, items) {
  stop();
  roots = (handles || []).filter(Boolean);
  seen = new Map((items || []).filter((i) => visible(i.path)).map((i) => [i.path, { file: i.file, stamp: stamp(i.file) }]));
  state.beside = roots.length === 1 && roots[0].kind === "directory" ? beside(roots[0]) : null;
  if (roots.length) save("handles", "last", roots);
  if (roots.length && wanted()) start(); else show();
}
async function start(first = watcher.every) {
  alive = true;
  show();
  soon(first);
  if (!("FileSystemObserver" in window)) return;
  try {  // tells at once, in a hidden tab too, where timers are slowed down
    const mine = eyes = new FileSystemObserver(() => soon(0));
    for (const r of roots) await mine.observe(r, { recursive: true });
  } catch (err) { eyes = null; }
}
function stop() {
  alive = false;
  clearTimeout(timer);
  eyes?.disconnect();
  eyes = null;
}
function soon(ms) {
  if (!alive || busy) return;
  clearTimeout(timer);
  timer = setTimeout(tick, ms);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden) soon(0); });

async function tick() {
  busy = true;
  let pause = eyes ? watcher.told : watcher.every;
  const mine = roots;
  try {
    const t0 = performance.now();
    let now = await look();
    pause = Math.max(pause, (performance.now() - t0) * 10);  // a source of thousands of files is looked at less often
    show();
    if (differ(seen, now).length) {
      const since = performance.now();
      for (let still = false; !still;) {
        await sleep(watcher.settle);
        const then = now;
        now = await look();
        still = !differ(then, now).length && (performance.now() - since > watcher.patience || [...seen.keys()].every((p) => now.has(p)));
      }
      if (alive && mine === roots && differ(seen, now).length) await take(now);
    }
  } catch (err) {
    if (mine === roots) {
      if (gone(err)) show("it is not there at the moment");
      else if (err.name !== "NotReadableError") { stop(); show("the browser does not let this page read it any more"); }  // NotReadable: written to while it was read
    }
  }
  busy = false;
  soon(pause);
}

/* the set with the changed files in it; the ones that did not change stay the objects they are */
async function take(now) {
  while (state.busy) await sleep(200);
  const changed = new Set(differ(seen, now)), have = new Map(state.target.map((f) => [f.path, f]));
  const ours = (path) => roots.some((r) => path === r.name || path.startsWith(r.name + "/"));
  const redo = [...changed].some(isPart);  // a designspace, its masters and their features make fonts together
  const files = state.target.filter((f) => !ours(f.path) || (f.source && !redo)), read = [];
  for (const [path, x] of now) {
    if (isPart(path)) { if (redo) read.push({ path, file: x.file }); }
    else if (changed.has(path)) read.push({ path, file: x.file });
    else if (have.has(path)) files.push(have.get(path));
  }
  files.push(...await readAll(read));
  seen = now;
  watcher.count++;
  const named = [...new Set([...changed].filter((p) => !isPart(p)).map(baseName))];
  await setTarget(files, { watched: true, said: named.length === 1 ? named[0] : named.length ? `${named.length} files` : "the sources" });
}

/* ---------- what the page shows ---------- */
function show(problem = "") {
  const el = $("#watch");
  el.hidden = !roots.length;
  if (!roots.length) return;
  $("#opt-watch").checked = alive;
  $("#watch-name").textContent = roots.length === 1 ? roots[0].name : `${roots.length} files`;
  $("#watch-say").textContent = problem || (alive ? "after an export the fonts that changed are checked again" : "");
  el.classList.toggle("bad", !!problem);
}
$("#opt-watch").onchange = async () => {
  const on = $("#opt-watch").checked;
  try { localStorage.setItem("fontqa:watch", on ? "1" : "0"); } catch (e) { /* storage may be blocked */ }
  if (!on) { stop(); show(); return; }
  if (await allowed(roots)) start(0); else show("the browser was not allowed to read it");
};
async function allowed(handles, mode = "read") {
  for (const h of handles) if (h.queryPermission && await h.queryPermission({ mode }) !== "granted" && await h.requestPermission({ mode }) !== "granted") return false;
  return true;
}

/* a file beside the fonts: written after the visitor has allowed it once */
const beside = (dir) => ({
  granted: false,
  async write(name, text) {
    if (!await allowed([dir], "readwrite")) return null;
    const out = await (await dir.getFileHandle(name, { create: true })).createWritable();
    await out.write(text);
    await out.close();
    this.granted = true;
    return dir.name;
  },
});

/* ---------- opening a folder ---------- */
/* asks for a folder; null when the browser has no such dialog (the page uses the old one then), [] when nothing was chosen */
export async function pickFolder() {
  if (!("showDirectoryPicker" in window)) return null;
  try {
    const dir = await window.showDirectoryPicker({ id: "fonts", mode: "read" });
    return { items: await itemsOf([dir]), handles: [dir] };
  } catch (err) { return err.name === "AbortError" ? { items: [], handles: [] } : null; }
}
/* the folder of the last visit, one click away */
export async function offerLast(open) {
  const kept = canWatch() && await load("handles", "last"), button = $("#pick-last");
  if (!kept || !kept.length || state.target.length) return;
  button.hidden = false;
  button.textContent = `Open ${kept.length === 1 ? kept[0].name : `the last ${kept.length} files`} again`;
  button.onclick = async () => {
    try {
      if (await allowed(kept)) await open(await itemsOf(kept), kept);
    } catch (err) {
      button.hidden = true;
      toast(gone(err) ? "It is not there any more" : "The browser did not open it");
    }
  };
}
