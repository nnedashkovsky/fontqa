/* The settings of the page as an address: a colleague opens it and checks with the same rules. Only settings are in it,
   after the #, which a browser never sends anywhere: no fonts, no names of the project, no findings. */

import { $, state } from "./base.js";
import { call } from "./engine.js";
import { useSettings } from "./inspection.js";
import { toast } from "./toast.js";

const LONG = 6000;  // characters of a link that mail and chat programs still take

/* reads the address once, when the page starts; the rules switched off and the limits join the decisions of the project */
export async function readLink() {
  const q = new URLSearchParams(location.hash.slice(1)), lv = state.lv;
  if (![..."level preset checks off limit charset".split(" ")].some((k) => q.has(k))) return;
  const known = new Set(lv.catalog.map((c) => c.id)), list = (k) => (q.get(k) || "").split(",").filter((id) => known.has(id));
  useSettings({ level: q.get("level"), preset: q.get("preset"), checks: q.has("checks") ? list("checks") : null });
  const limits = Object.fromEntries((q.get("limit") || "").split(",").map((x) => x.split(":")).filter(([id, v]) => id in lv.limits && Number.isFinite(+v)).map(([id, v]) => [id, +v]));
  const off = list("off").map((check) => ({ check, why: "from a link", on: "" }));
  if (off.length || Object.keys(limits).length) state.linked = { off, limits, seen: new Set() };
  for (const one of q.getAll("charset")) {
    const [name, ...text] = one.split("=");
    try {
      const { count } = await call("charset", { text: text.join("="), filename: null });
      if (count && !state.charsets.some((c) => c.name === name)) state.charsets.push({ name, text: text.join("="), filename: null, count });
    } catch (err) { /* a damaged link */ }
  }
  return true;
}

$("#copy-link").onclick = async () => {
  const q = new URLSearchParams(), d = state.project?.decided;
  q.set("level", state.level);
  if (state.selection) q.set("checks", [...state.selection].join(",")); else if (state.preset !== "all") q.set("preset", state.preset);
  if (d?.off.length) q.set("off", d.off.map((x) => x.check).join(","));
  if (d && Object.keys(d.limits).length) q.set("limit", Object.entries(d.limits).map(([k, v]) => `${k}:${v}`).join(","));
  const left = [];
  for (const c of state.charsets) {
    const more = `${c.name}=${c.text}`;
    if (!c.filename && encodeURIComponent(more).length + q.toString().length < LONG) q.append("charset", more); else left.push(c.name);
  }
  const url = `${location.origin}${location.pathname}#${q.toString().replace(/%2C/g, ",").replace(/%3A/g, ":")}`;
  try { await navigator.clipboard.writeText(url); } catch (err) { return toast("The browser did not let the link into the clipboard"); }
  toast(`Link copied: the settings only, no fonts and no findings${left.length ? `. Too long for a link: ${left.join(", ")}` : ""}`);
};
/* settings changed by hand are not those of the link any more */
$("#setup").addEventListener("change", () => { if (location.hash) history.replaceState(null, "", location.pathname + location.search); });
$("#lv-pick").addEventListener("click", () => { if (location.hash) history.replaceState(null, "", location.pathname + location.search); });
