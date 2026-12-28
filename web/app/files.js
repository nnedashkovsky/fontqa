/* Files from a drop or a file dialog, and fonts loaded into the browser.

   Every font is loaded with FontFace: in Chrome and Firefox that runs it through OTS, so a rejected load is a
   real "browsers will drop this font" finding, and an accepted one gives the face to draw samples with. */

import { $, FONT_RE } from "./base.js";

/* ---------- reading files ---------- */
export const visible = (path) => !path.split("/").some((p) => p.startsWith(".")) && FONT_RE.test(path);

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
  return Promise.all(keep.map(async (i) => ({ path: i.path, buf: await i.file.arrayBuffer() })));
}

let faceSeq = 0;
export async function loadFace(f) {
  const family = "chk" + (++faceSeq);
  try {
    const ff = new FontFace(family, f.buf.slice(0));
    await ff.load();
    document.fonts.add(ff);
    f.face = family; f.ots = "ok";
  } catch (err) {
    f.face = null; f.ots = String(err && err.message || err);
  }
  return f;
}

/* ---------- drop zones ---------- */
export function dropZone(el, onItems, input) {
  el.addEventListener("dragover", (e) => { e.preventDefault(); el.classList.add("over"); });
  el.addEventListener("dragleave", () => el.classList.remove("over"));
  el.addEventListener("drop", async (e) => {
    e.preventDefault(); el.classList.remove("over");
    onItems(await fromDrop(e.dataTransfer));
  });
  if (input) {
    el.addEventListener("click", () => input.click());
    el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
    input.onchange = () => { onItems(fromInput(input)); input.value = ""; };
  }
}
