/* Files from a drop or a file dialog, and fonts loaded into the browser.

   Every font is loaded with FontFace: in Chrome and Firefox that runs it through OTS, so a rejected load is a
   real "browsers will drop this font" finding, and an accepted one gives the face to draw samples with.

   A source is a .ufo folder, a .designspace with its masters, or an archive of either. Its files go to the engine as
   they are (core/sources.py); a scratch font comes back under the name of the source and is used like any font here. */

import { $, FONT_RE } from "./base.js";
import { call, engineReady } from "./engine.js";

/* ---------- reading files ---------- */
const PART_RE = /\.ufo\/|\.(designspace|fea)$/i;       // a file of a source, wherever it lies
const PACKED_RE = /^[^/]+\.(zip|ufoz|ufo)$/i;          // an archive given by itself; Safari hands a .ufo over as a zip called .ufo
export const isPart = (path) => PART_RE.test(path) || (PACKED_RE.test(path) && !FONT_RE.test(path));
export const visible = (path) => !path.split("/").some((p) => p.startsWith(".") || p === "__MACOSX")
  && (FONT_RE.test(path) || PART_RE.test(path) || PACKED_RE.test(path));

/* Files of sources out, one scratch font for each source in. Everything else stays. */
export async function prepareSources(files) {
  const plain = (f) => f.source || (FONT_RE.test(f.path) && !PART_RE.test(f.path));  // a scratch font made before stays
  const parts = files.filter((f) => !plain(f));
  // feature files alone are not a source
  if (!parts.some((f) => !/\.fea$/i.test(f.path) || /\.ufo\//i.test(f.path))) return files.filter(plain);
  await engineReady;
  const made = await call("sources", { files: parts.map(({ path, buf }) => ({ path, buf })) });
  return [...files.filter(plain), ...made].sort((a, b) => (a.path < b.path ? -1 : 1));
}

/* handles of what is dropped, where the browser gives them: a folder can be looked at again without a new drop (watch.js).
   They must be asked for while the drop is being handled */
export const handlesOf = (dt) => Promise.all([...dt.items].filter((i) => i.kind === "file").map((i) => i.getAsFileSystemHandle?.().catch(() => null)));

export async function fromDrop(dt) {
  const entries = [...dt.items].map((i) => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean);
  if (!entries.length) return [...dt.files].map((f) => ({ file: f, path: f.name }));
  const out = [];
  async function walk(entry, prefix) {
    if (entry.isFile) {
      const file = await new Promise((res, rej) => entry.file(res, rej));
      out.push({ file, path: prefix + entry.name });
    } else if (entry.isDirectory) {
      const reader = entry.createReader();
      for (;;) {
        const batch = await new Promise((res, rej) => reader.readEntries(res, rej));
        if (!batch.length) break;
        for (const e of batch) await walk(e, prefix + entry.name + "/");
      }
    }
  }
  for (const e of entries) await walk(e, "");
  return out;
}
export const fromInput = (input) => [...input.files].map((f) => ({ file: f, path: f.webkitRelativePath || f.name }));

export async function readAll(items) {
  const keep = items.filter((i) => visible(i.path)).sort((a, b) => a.path.localeCompare(b.path));
  const out = [];
  for (let i = 0; i < keep.length; i += 500) {  // a source is thousands of small files: not all of them open at once
    out.push(...await Promise.all(keep.slice(i, i + 500).map(async (k) => ({ path: k.path, buf: await k.file.arrayBuffer() }))));
  }
  return out;
}

let faceSeq = 0;
const faces = new Map();
/* fonts that left the set go out of the browser too, once the test page has drawn the new ones */
export function dropFaces(files) {
  setTimeout(() => { for (const f of files) if (f.face) { document.fonts.delete(faces.get(f.face)); faces.delete(f.face); } }, 5000);
}
export async function loadFace(f) {
  const family = "chk" + (++faceSeq);
  try {
    const ff = new FontFace(family, f.buf.slice(0));
    await ff.load();
    document.fonts.add(ff);
    faces.set(family, ff);
    f.face = family; f.ots = "ok";
  } catch (err) {
    // of a scratch font the browser's opinion says nothing about the source
    f.face = null; f.ots = f.source ? "ok" : String(err && err.message || err);
  }
  return f;
}

/* ---------- drop zones ---------- */
export function dropZone(el, onItems, input) {
  el.addEventListener("dragover", (e) => { e.preventDefault(); el.classList.add("over"); });
  el.addEventListener("dragleave", () => el.classList.remove("over"));
  el.addEventListener("drop", async (e) => {
    e.preventDefault(); el.classList.remove("over");
    const handles = handlesOf(e.dataTransfer);
    onItems(await fromDrop(e.dataTransfer), await handles);
  });
  if (input) {
    el.addEventListener("click", () => input.click());
    el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
    input.onchange = () => { onItems(fromInput(input)); input.value = ""; };
  }
}
