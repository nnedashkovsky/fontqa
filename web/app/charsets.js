/* The visitor's own character sets, kept in this browser only. */

import { $, esc, state } from "./base.js";
import { call } from "./engine.js";

/* ---------- own character sets (kept in this browser only) ---------- */
function saveCharsets() {
  try { localStorage.setItem("fontqa:charsets", JSON.stringify(state.charsets.map(({ name, text, filename }) => ({ name, text, filename })))); } catch (e) { /* storage may be blocked */ }
}
export function renderCharsets() {
  $("#own-count").textContent = state.charsets.length ? `· ${state.charsets.length} set${state.charsets.length > 1 ? "s" : ""}` : "";
  $("#own-list").innerHTML = state.charsets.map((c, i) =>
    `<div class="own-item"><b>${esc(c.name)}</b><span class="muted">${c.count} characters</span><button data-rm="${i}">Remove</button></div>`).join("");
}
async function addCharset(name, text, filename) {
  const msg = $("#own-msg");
  if (!text.trim()) { msg.textContent = "nothing to add"; return false; }
  try {
    const { count } = await call("charset", { text, filename });
    if (!count) { msg.textContent = "the set is empty"; return false; }
    const label = name.trim() || "My character set";
    state.charsets = state.charsets.filter((c) => c.name !== label).concat([{ name: label, text, filename: filename || null, count }]);
    saveCharsets();
    renderCharsets();
    msg.textContent = `${label}: ${count} characters`;
    return true;
  } catch (err) {
    msg.innerHTML = `<span style="color:var(--warn)">${esc(String(err.message).split("\n").filter(Boolean).slice(-1)[0].replace(/^.*CharsetError: /, ""))}</span>`;
    return false;
  }
}
$("#own-add").onclick = async () => {
  if (await addCharset($("#own-name").value, $("#own-text").value, null)) { $("#own-text").value = ""; $("#own-name").value = ""; }
};
$("#own-file").onclick = () => $("#own-in").click();
$("#own-in").onchange = async () => {
  const f = $("#own-in").files[0];
  if (f) await addCharset($("#own-name").value || f.name.replace(/\.[^.]+$/, ""), await f.text(), f.name);
  $("#own-in").value = "";
};
$("#own-list").onclick = (e) => {
  const b = e.target.closest("[data-rm]");
  if (!b) return;
  state.charsets.splice(Number(b.dataset.rm), 1);
  saveCharsets();
  renderCharsets();
};
export async function restoreCharsets() {
  let saved = [];
  try { saved = JSON.parse(localStorage.getItem("fontqa:charsets") || "[]"); } catch (e) { /* none */ }
  for (const c of saved) {
    try { const { count } = await call("charset", { text: c.text, filename: c.filename }); state.charsets.push({ ...c, count }); } catch (e) { /* a stale set is dropped */ }
  }
  renderCharsets();
}
