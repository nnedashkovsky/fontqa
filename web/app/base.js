/* What every module shares: short helpers and the state of the page. */

export const $ = (s) => document.querySelector(s);
export const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
export const FONT_RE = /\.(otf|ttf|woff2?)$/i;
export const baseName = (path) => path.split("/").pop();
export const SAMPLE = "Hamburgefonstiv 0123 ÀÉÎõüß";

export const state = {
  env: null,
  target: [],          // [{path, buf, face, ots}]
  refs: [],            // same, plus {custom}
  results: {},         // inventory, references, shape, hyperglot, fontbakery
  preset: "all",       // a name from the core's PRESETS
  selection: null,     // a Set of check ids when the user picked checks one by one
  busy: false,         // an inspection is running (the button and the automatic run share it)
  levelChosen: false,  // the visitor has picked a level before: only then is the run automatic
  report: null,
  charsets: [],        // the visitor's own character sets: [{name, text, filename, count}]
  project: null,       // {key, name, decided}: what is decided for the family on the page (project.js)
  linked: null,        // {off, limits, seen} of a link with settings (link.js)
  beside: null,        // the folder the fonts come from, when it is watched: {granted, write(name, text)}
  left: new Set(),     // files taken out of the set by hand: an export does not bring them back, a new drop does
};
