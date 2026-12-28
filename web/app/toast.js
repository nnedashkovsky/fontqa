/* One line at the foot of the window: what has just happened, and the way back. */

import { $ } from "./base.js";

let timer = 0;
export function toast(text, label, act) {
  const el = $("#toast");
  el.hidden = false;
  el.innerHTML = `<span></span>${label ? `<button type="button" class="btn"></button>` : ""}`;
  el.firstChild.textContent = text.length > 160 ? text.slice(0, 157) + "…" : text;
  if (label) {
    el.lastChild.textContent = label;
    el.lastChild.onclick = () => { el.hidden = true; act(); };
  }
  clearTimeout(timer);
  timer = setTimeout(() => { el.hidden = true; }, label ? 9000 : 5000);
}
$("#toast").onmouseenter = () => clearTimeout(timer);
$("#toast").onmouseleave = () => { timer = setTimeout(() => { $("#toast").hidden = true; }, 3000); };
