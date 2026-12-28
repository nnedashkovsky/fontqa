/* Font QA worker: the Python core under Pyodide, off the main thread.

   The page posts {id, cmd, ...}; the worker answers {id, ok, result|error} and
   streams {type:"progress"} while it works. Fonts are written into Pyodide's
   in-memory file system under /in/<role>/<path>, so the Python core sees the
   same relative paths the terminal run sees. What the core keeps from one question
   to the next (the last run, the build before) lives in core/session.py. Facts are
   cached in IndexedDB by sha256 + a fingerprint of core/facts.py: a second look at the
   same delivery skips parsing. The builds of a project are kept there too: what was
   found, and measurements to compare with, no outlines.

   harfbuzzjs is loaded here too and exposed as self.hb; core/hbshim.py turns
   it into `uharfbuzz` for Python. */

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.28.3/full/";
const HBJS = "https://cdn.jsdelivr.net/npm/harfbuzzjs@0.4.7/";
importScripts(PYODIDE + "pyodide.js", HBJS + "hb.js", HBJS + "hbjs.js");

let py = null;
let env = null;

const post = (msg) => self.postMessage(msg);
const status = (text) => post({ type: "status", text });

/* The core and the rule cards come as one file (core.bundle.json, see bundle.py). A host without it
   (an old deployment) is read file by file, as before. */
async function fetchBundle() {
  const res = await fetch("../core.bundle.json", { cache: "no-cache" });
  if (res.ok) return res.json();
  const list = await (await fetch("../core/__list.json", { cache: "no-store" })).json();
  const names = list.files.filter((f) => f.endsWith(".py") || f.startsWith("data/"));
  const core = {};
  await Promise.all(names.map(async (f) => { core[f] = await (await fetch("../core/" + f, { cache: "no-cache" })).text(); }));
  const rules = {};
  try {
    const rl = await (await fetch("../rules/__list.json", { cache: "no-store" })).json();
    await Promise.all(rl.files.filter((f) => f.endsWith(".md") && !f.includes("/")).map(async (f) => {
      rules[f] = await (await fetch("../rules/" + f, { cache: "no-cache" })).text();
    }));
  } catch (err) { /* no cards: the report falls back to the short texts in the code */ }
  return { hash: "", core, rules };
}

async function boot() {
  const t0 = performance.now();
  status("loading");
  // started together: the core bundle and HarfBuzz download while Pyodide itself loads
  const bundle = fetchBundle();
  const harfbuzz = createHarfBuzz({ locateFile: (f) => HBJS + f }).then((h) => hbjs(h));
  py = await loadPyodide({ indexURL: PYODIDE });
  status("loading fontTools");
  await py.loadPackage(["fonttools", "brotli"]);
  status("loading HarfBuzz");
  self.hb = await harfbuzz;
  // glyph id, cluster, x advance, x offset, y offset per glyph, flat: Python reads it as one buffer
  // instead of converting thousands of small objects (core/hbshim.py)
  self.hbFlat = (buffer) => {
    const j = buffer.json();
    const out = new Int32Array(j.length * 6);
    j.forEach((g, i) => out.set([g.g, g.cl, g.ax, g.ay, g.dx, g.dy], i * 6));
    return out;
  };
  status("loading the checker core");
  const files = await bundle;
  for (const [f, text] of Object.entries(files.core)) {
    py.FS.mkdirTree(("/app/core/" + f).split("/").slice(0, -1).join("/"));
    py.FS.writeFile("/app/core/" + f, text);
  }
  py.FS.mkdirTree("/app/rules");
  for (const [f, text] of Object.entries(files.rules)) py.FS.writeFile("/app/rules/" + f, text);
  py.runPython(`import sys\nif "/app" not in sys.path: sys.path.insert(0, "/app")`);
  env = JSON.parse(py.runPython(`import json\nfrom core.inventory import environment\njson.dumps(environment())`));
  env.levels = JSON.parse(py.runPython(`import json\nfrom core import levels\nfrom core.checks import load_all, PRESETS, CATEGORIES, catalog\nfrom core import limits\nload_all()\njson.dumps({"css": levels.CSS, "panel": levels.panel(), "presets": PRESETS, "categories": CATEGORIES, "catalog": catalog(), "limits": limits.catalog()})`));
  env.harfbuzz = self.hb.version_string();
  env.pyodide = py.version;
  env.bundle = files.hash;
  env.boot_ms = Math.round(performance.now() - t0);
  post({ type: "ready", env });
  // micropip is only for packages added later (xlsx, variable-font checks, Font Bakery): load it after the page is ready
  micropipReady = py.loadPackage("micropip");
}
let micropipReady = Promise.resolve();

/* Pure-Python packages are installed from wheels served next to the site (wheels.json), so no request goes
   to PyPI; a host without them (the local server) falls back to PyPI. */
let wheelIndex;
async function ensurePackages(names) {
  await micropipReady;
  if (wheelIndex === undefined) {
    try { const r = await fetch("../wheels.json"); wheelIndex = r.ok ? await r.json() : null; } catch (err) { wheelIndex = null; }
  }
  const urls = {};
  for (const n of names) urls[n] = ((wheelIndex || {})[n] || []).map((f) => new URL("../wheels/" + f, self.location.href).href);
  py.globals.set("PKGS", JSON.stringify(names));
  py.globals.set("WHEEL_URLS", JSON.stringify(urls));
  await py.runPythonAsync(`
import importlib, json, micropip
for name in json.loads(PKGS):
    try:
        importlib.import_module(name)
    except ImportError:
        urls = json.loads(WHEEL_URLS).get(name)
        if urls:
            await micropip.install(urls, deps=False)
        else:
            await micropip.install(name)
`);
}

/* ---------- what stays in this browser (IndexedDB) ---------- */

let opened = null;
function idb() {
  if (!opened) {
    opened = new Promise((resolve, reject) => {
      const req = indexedDB.open("fontqa", 3);
      req.onupgradeneeded = () => {
        for (const s of ["facts", "blobs", "builds", "snaps"]) {
          if (!req.result.objectStoreNames.contains(s)) req.result.createObjectStore(s);
        }
      };
      req.onblocked = () => reject(new Error("a page of an older version is open in another tab"));
      req.onsuccess = () => {
        const db = req.result;
        db.onversionchange = () => { db.close(); opened = null; };
        db.onclose = () => { opened = null; };
        resolve(db);
      };
      req.onerror = () => reject(req.error);
    });
    opened.catch(() => { opened = null; });
  }
  return opened;
}

async function cacheGet(keys, storeName = "facts") {
  try {
    const db = await idb();
    const store = db.transaction(storeName).objectStore(storeName);
    const out = {};
    await Promise.all(keys.map((k) => new Promise((res) => {
      const r = store.get(k);
      r.onsuccess = () => { if (r.result) out[k] = r.result; res(); };
      r.onerror = () => res();
    })));
    return out;
  } catch (e) { return {}; }
}

async function cachePut(entries, storeName = "facts") {
  try {
    const db = await idb();
    const tx = db.transaction(storeName, "readwrite");
    for (const [k, v] of entries) tx.objectStore(storeName).put(v, k);
    await new Promise((res) => { tx.oncomplete = res; tx.onerror = res; });
  } catch (e) { /* cache is a convenience; the run never depends on it */ }
}

async function sha256(buf) {
  const d = await crypto.subtle.digest("SHA-256", buf);
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/* The builds of a project, oldest first: {id, project, at, entry, snap}. `entry` is what core/history.py keeps of an
   inspection; `snap` says that measurements of the build lie in the store beside it. The id sorts by time. */
const KEEP_BUILDS = 30;  // the last ones; of older ones the last of every day
const buildId = (project, at) => `${project}|${String(Math.round(at)).padStart(15, "0")}`;

async function buildsOf(project) {
  try {
    const db = await idb();
    return await new Promise((res, rej) => {
      const r = db.transaction("builds").objectStore("builds").getAll(IDBKeyRange.bound(project + "|", project + "|\uffff"));
      r.onsuccess = () => res(r.result.sort((a, b) => a.at - b.at));
      r.onerror = () => rej(r.error);
    });
  } catch (e) { return []; }
}

async function dropBuilds(ids) {
  if (!ids.length) return;
  try {
    const db = await idb();
    const tx = db.transaction(["builds", "snaps"], "readwrite");
    for (const id of ids) { tx.objectStore("builds").delete(id); tx.objectStore("snaps").delete(id); }
    await new Promise((res) => { tx.oncomplete = res; tx.onerror = res; });
  } catch (e) { /* nothing was kept */ }
}

/* older builds are thinned out to one a day */
async function thin(project) {
  const old = (await buildsOf(project)).slice(0, -KEEP_BUILDS);
  await dropBuilds(old.filter((b, i) => old[i + 1] && b.entry.when.slice(0, 10) === old[i + 1].entry.when.slice(0, 10)).map((b) => b.id));
}

const filesOf = (facts) => Object.fromEntries(facts.map((f) => [f.path, (f.source || f).sha256.slice(0, 16)]));
const sameFiles = (a, b) => Object.keys(a).length === Object.keys(b).length && Object.keys(a).every((p) => a[p] === b[p]);

/* the measurements of a build, packed by Python a moment ago, beside its entry */
const PACKED = "/tmp/snapshot.z";
async function keepSnap(build) {
  await cachePut([[build.id, py.FS.readFile(PACKED).slice().buffer]], "snaps");
  await cachePut([[build.id, { ...build, snap: true }]], "builds");
  await thin(build.project);
}

/* the measurements of builds, written where Python reads them */
async function snapFiles(ids) {
  const found = await cacheGet(ids, "snaps");
  py.FS.mkdirTree("/in/builds");
  return ids.filter((id) => found[id]).map((id, n) => {
    const file = `/in/builds/${n}.z`;
    py.FS.writeFile(file, new Uint8Array(found[id]));
    return { build: id, file };
  });
}

/* ---------- commands ---------- */

function writeFiles(role, files) {
  for (const f of files) {
    const full = `/in/${role}/${f.path}`;
    py.FS.mkdirTree(full.split("/").slice(0, -1).join("/"));
    py.FS.writeFile(full, new Uint8Array(f.buf));
  }
}

async function runPy(code, args) {
  await micropipReady;
  py.globals.set("ARGS", JSON.stringify(args || {}));
  py.globals.set("progress_js", (n, total, path) => post({ type: "progress", n, total, path }));
  const out = await py.runPythonAsync(code);
  return JSON.parse(out);
}

let known = new Map();  // sha256 -> facts of the set in the engine: a file that stayed is not read again

const commands = {
  /* `files` are written; a set exported again names all its files in `shas` {path: hash} and brings only the changed ones */
  async inventory({ role, files, shas: named, again }) {
    if (role === "previous") {  // another previous build: nothing of the last one stays
      await runPy(`
import json, shutil
shutil.rmtree("/in/previous", ignore_errors=True)
json.dumps(1)
`);
    }
    const shas = named || Object.fromEntries(await Promise.all(files.map(async (f) => [f.path, await sha256(f.buf)])));
    const paths = Object.keys(shas);
    if (role === "target") {
      if (!again) known = new Map();
      await runPy(`
import json
from core.session import here
a = json.loads(ARGS)
json.dumps(here.place(a["paths"], a["fresh"], a["again"]))
`, { paths, fresh: files.map((f) => f.path), again: !!again });
    }
    writeFiles(role, files);
    const asked = Object.values(shas).filter((s) => !known.has(s));
    const hits = await cacheGet(asked.map((s) => `${env.facts_rev}:${s}`));
    const cached = {};
    for (const s of Object.values(shas)) { const f = known.get(s) || hits[`${env.facts_rev}:${s}`]; if (f) cached[s] = f; }
    const inv = await runPy(`
import json
from core.session import here
a = json.loads(ARGS)
json.dumps(here.inventory(a["role"], a["paths"], a["cached"], a["shas"], lambda n, t, p: progress_js(n, t, p)), ensure_ascii=False, sort_keys=True)
`, { role, paths, cached, shas });
    if (role === "target") known = new Map(inv.files.filter((f) => !f.error).map(({ path, lineage, ...rest }) => [rest.sha256, rest]));
    const fresh = inv.files.filter((f) => !f.error && !cached[f.sha256]);
    await cachePut(fresh.map((f) => {
      const { path, lineage, ...rest } = f;
      return [`${env.facts_rev}:${f.sha256}`, rest];
    }));
    inv.cache = { hits: Object.keys(cached).length, stored: fresh.length };
    return inv;
  },

  // sources (UFO, designspace, archives) in, one scratch font for each out: core/sources.py
  async sources({ files }) {
    status("reading sources");
    await runPy(`
import json, shutil
shutil.rmtree("/in/intake", ignore_errors=True)
json.dumps(1)
`);
    writeFiles("intake", files);
    const made = await runPy(`
import json, os, shutil
from core import inventory
top = "/in/intake"
found = inventory.collect([os.path.join(top, n) for n in sorted(os.listdir(top))], progress=lambda n, t, p: progress_js(n, t, p))
shutil.rmtree(top, ignore_errors=True)
json.dumps(found)
`);
    const out = made.map(([full, path]) => ({ path, buf: py.FS.readFile(full).slice().buffer, source: !/\.(otf|ttf|woff2?|ttc|otc)$/i.test(path) }));
    await runPy(`
import json
from core import sources
sources.forget()
json.dumps(1)
`);
    return out;
  },

  async shape({ role, paths }) {
    return runPy(`
import json
from core import hbshim
hbshim.install()
from core.inventory import environment
from core.shaping import shape_files
a = json.loads(ARGS)
r = shape_files([(f"/in/{a['role']}/{p}", p) for p in a["paths"]])
r["environment"] = environment()
json.dumps(r, ensure_ascii=False, sort_keys=True)
`, { role, paths });
  },

  async probe({ tool, role, paths, marks }) {
    status(`preparing ${tool}`);
    const t0 = performance.now();
    // Hyperglot pickles its parsed language database; keep it between visits
    const HG_CACHE = "/tmp/.hyperglot-cache", HG_KEY = "hyperglot-0.8.1";
    if (tool === "hyperglot") {
      const hit = (await cacheGet([HG_KEY], "blobs"))[HG_KEY];
      if (hit) { py.FS.mkdirTree("/tmp"); py.FS.writeFile(HG_CACHE, new Uint8Array(hit)); }
    }
    py.globals.set("status_js", (line) => status(`${tool}: ${line}`));
    const setup = await runPy(`
import json
from core import browser
json.dumps(await browser.prepare(json.loads(ARGS)["tool"], report=status_js))
`, { tool });
    if (!setup.ok) return { setup, result: null };
    status(`running ${tool}`);
    const result = await runPy(`
import json, os
from core import probes
from core.inventory import environment
a = json.loads(ARGS)
paths = [(f"/in/{a['role']}/{p}", os.path.basename(p)) for p in a["paths"]]
if a["tool"] == "fontbakery":
    r = probes.run_fontbakery(paths)
else:
    r = probes.run_hyperglot(paths, marks=a.get("marks", False))
r["environment"] = environment()
json.dumps(r, ensure_ascii=False, sort_keys=True)
`, { tool, role, paths, marks: !!marks });
    if (tool === "hyperglot") {
      // the pickle fills up language by language during the run, so save it after
      try { await cachePut([[HG_KEY, py.FS.readFile(HG_CACHE).slice().buffer]], "blobs"); } catch (e) { /* no cache written */ }
    }
    setup.ms = Math.round(performance.now() - t0);
    return { setup, result };
  },

  async inspect({ role, paths, facts, ots, fontbakery, fontJson, attachments, profile, level, preset, only, charsets, project, decided, when }) {
    const t0 = performance.now();
    // the build before, for "new since the last build"; a build looked at twice stays one
    const past = role === "target" && project ? await buildsOf(project) : [], files = filesOf(facts);
    const twin = past.find((b) => sameFiles(b.entry.files, files));
    const before = past.filter((b) => b !== twin && (!twin || b.at < twin.at)).at(-1);
    let fb = null;
    if (fontbakery) {
      status("preparing Font Bakery");
      py.globals.set("status_js", (line) => status(`fontbakery: ${line}`));
      const setup = await runPy(`
import json
from core import browser
json.dumps(await browser.prepare("fontbakery", report=status_js))
`, {});
      if (setup.ok) {
        status("running Font Bakery");
        fb = await runPy(`
import json
from core import probes
a = json.loads(ARGS)
json.dumps(probes.run_fontbakery([(f"/in/{a['role']}/{p}", p) for p in a["paths"] if p.lower().endswith((".ttf", ".otf"))]))
`, { role, paths });
      }
    }
    if ((facts || []).some((f) => f.variation || (f.source && f.source.designspaces.length))) {  // varLib.interpolatable matches contours with munkres
      status("preparing the variable-font checks");
      await ensurePackages(["munkres"]);
    }
    status("inspecting");
    py.globals.set("stage_js", (text) => post({ type: "stage", text }));
    const out = await runPy(`
import json
from core import hbshim
hbshim.install()  # vf.vs_static shapes text through the uharfbuzz API
from core.charset_input import parse as parse_charset
from core.session import here
a = json.loads(ARGS)
own = {c["name"]: parse_charset(c["text"], c.get("filename")) for c in (a["charsets"] or [])}
prof = None
if a["profile"]:  # window.checker.runInspection({profile: true}) — where the browser spends its time
    import cProfile
    prof = cProfile.Profile()
    prof.enable()
out = here.inspect(a["role"], a["paths"], a["facts"], ots=a["ots"], fontbakery=a["fb"], font_json=a["fontJson"], level=a["level"], preset=a["preset"], only=a["only"],
                   charsets=own, attached=a["attachments"], decided=a["decided"], before=a["before"], same=a["same"], when=a["when"],
                   progress=lambda n, t, p: progress_js(n, t, p), stage=lambda text: stage_js(text))
profile = ""
if prof:
    import io, pstats
    prof.disable()
    buf = io.StringIO()
    pstats.Stats(prof, stream=buf).sort_stats("cumulative").print_stats(60)
    buf.write(chr(10) + "--- by own time" + chr(10))  # no backslashes inside the JS template
    pstats.Stats(prof, stream=buf).sort_stats("tottime").print_stats(40)
    profile = buf.getvalue()
json.dumps({**out, "profile": profile, "stood": here.stood()}, ensure_ascii=False, sort_keys=True)
`, { role, paths, facts, ots, fb, fontJson: fontJson || null, attachments: attachments !== false, profile: !!profile, level: level || "designer", preset: preset || null, only: only || null,
      charsets: charsets || [], decided: decided || null, before: before ? before.entry : null, same: twin ? twin.entry : null, when: when || "" });
    out.ms = Math.round(performance.now() - t0);
    if (role === "target" && project) {
      const at = twin ? twin.at : Math.max(Date.now(), past.length ? past.at(-1).at + 1 : 0);
      await cachePut([[buildId(project, at), { id: buildId(project, at), project, at, entry: out.entry, snap: !!(twin && twin.snap) }]], "builds");
      await thin(project);
    }
    // the build before can be compared with when it has been measured, or when its fonts are still here
    out.before = before && (before.snap || (out.stood && sameFiles(out.stood, before.entry.files))) ? before.id : null;
    delete out.stood;
    return out;
  },

  // the report with other decisions in it; nothing is measured again
  async settle({ decided }) {
    return runPy(`
import json
from core.session import here
json.dumps(here.settle(json.loads(ARGS)["decided"]), ensure_ascii=False, sort_keys=True)
`, { decided });
  },
  async decide({ decided, key, kind, note, on }) {
    return runPy(`
import json
from core.session import here
a = json.loads(ARGS)
json.dumps(here.decide(a["decided"], a["key"], a["kind"], a["note"], a["on"]), ensure_ascii=False, sort_keys=True)
`, { decided: decided || null, key, kind: kind || null, note: note || "", on: on || "" });
  },
  // a file of decisions: checked, laid over what the browser has, written as text
  async decisions({ mine, other }) {
    return runPy(`
import json
from core import decisions
a = json.loads(ARGS)
try:
    data = decisions.check(a["mine"]) if a["mine"] else decisions.empty()
    if a["other"] is not None:
        data = decisions.merge(data, decisions.check(a["other"]))
    out = {"decided": data, "text": decisions.dump(data)}
except decisions.DecisionError as err:
    out = {"error": str(err)}
json.dumps(out, ensure_ascii=False)
`, { mine: mine || null, other: other ?? null });
  },

  // a person's character set is read here too, so the page can say at once whether it parses and how many characters it has
  async charset({ text, filename }) {
    return runPy(`
import json
from core.charset_input import parse
a = json.loads(ARGS)
json.dumps({"count": len(parse(a["text"], a["filename"]))})
`, { text, filename: filename || null });
  },

  // an attachment page is built when someone opens it: building all of them took most of a check
  async page({ name, paths, facts, refs, title, issues }) {
    return runPy(`
import json
from core import hbshim
hbshim.install()
from core import attachments as att
a = json.loads(ARGS)
if a["name"] == "menus.html":
    html = att.menus_page(a["issues"])
else:
    att.REF_DIR = "/in/reference/PT-EXPERT_FONTS"
    from core.session import here
    views = here.views("target", a["paths"], a["facts"])
    up, it = att.default_refs([(p.split("/")[-1].rsplit(".", 1)[0], f"/in/reference/{p}") for p in a["refs"]])
    html = att.build_one(views, a["name"], up, it, a["title"])
json.dumps({"html": html})
`, { name, paths, facts, refs: refs || [], title, issues });
  },

  // the workbook is built when someone asks for it: openpyxl is installed then, not at every check
  async xlsx({ issues }) {
    await ensurePackages(["openpyxl"]);
    return runPy(`
import base64, json
from core.report_xlsx import render
json.dumps({"xlsx": base64.b64encode(render(json.loads(ARGS)["issues"])).decode()})
`, { issues });
  },

  // the test page: what the font does with a text and why (core/bench.py); facts come once per file
  async bench({ fn, path, facts, args }) {
    return runPy(`
import json
from core import hbshim
hbshim.install()
from core import bench
a = json.loads(ARGS)
json.dumps(bench.call(a["fn"], f"/in/target/{a['path']}", a["facts"], a["args"]), ensure_ascii=False)
`, { fn, path, facts: facts || null, args: args || {} });
  },

  // a build measured into a file, to compare a later one with it when the fonts are not kept (core/snapshot.py)
  async snapshot({ paths, facts, project }) {
    const data = await runPy(`
import json
from core.session import here
a = json.loads(ARGS)
data = here.snapshot("target", a["paths"], a["facts"], progress=lambda n, t, p: progress_js(n, t, p))
here.pack(data, a["into"])
json.dumps(data, ensure_ascii=False)
`, { paths, facts, into: PACKED });
    const build = project && (await buildsOf(project)).find((b) => sameFiles(b.entry.files, filesOf(facts)));
    if (build && !build.snap) await keepSnap(build);
    return data;
  },

  // what changed against an older build: fonts written under /in/previous before, a snapshot, a build kept here ({build}),
  // or {last: true}, the set that stood in the engine before this one
  async changes({ previous, paths, facts }) {
    status("comparing the builds");
    if (previous.build) {
      const [found] = await snapFiles([previous.build]);
      if (!found) return { error: "the measurements of this build are not kept any more" };
      previous = found;
    }
    return runPy(`
import json
from core import snapshot
from core.session import here
a = json.loads(ARGS)
try:
    out = here.changes(a["previous"], a["paths"], a["facts"], lambda n, t, p: progress_js(n, t, p))
except snapshot.SnapshotError as err:
    out = {"error": str(err)}
json.dumps(out, ensure_ascii=False)
`, { previous, paths, facts });
  },

  // the fonts a snapshot of the set would measure, none of a build too big to be measured without being asked
  async worth() {
    return runPy(`
import json
from core.session import here
json.dumps(here.worth())
`);
  },
  // one font at a time, when nobody asks anything: a question of the page waits for one font, not for the family
  async measure({ path }) {
    return runPy(`
import json
from core.session import here
json.dumps(here.measure(json.loads(ARGS)["path"]))
`, { path });
  },

  // keeps the measurements of a build with its entry: of the one just inspected, or of an older one whose fonts lie under /in/previous
  async remember({ project, paths, facts, older }) {
    const list = await buildsOf(project), files = older ? older.entry.files : filesOf(facts);
    let build = list.find((b) => sameFiles(b.entry.files, files));
    if (!build && older) {
      let at = Date.parse(older.entry.when.replace(" ", "T")) || (list.length ? list[0].at : Date.now()) - 1;
      while (list.some((b) => b.at === at)) at--;
      build = { id: buildId(project, at), project, at, entry: older.entry, snap: false };
    }
    if (!build || build.snap) return false;
    const done = await runPy(`
import json
from core.session import here
a = json.loads(ARGS)
old = a["older"]
small = not old or here.worth(a["facts"])
if small:
    here.pack(here.snapshot("previous" if old else "target", a["paths"], a["facts"], old and old["issues"]), a["into"])
json.dumps(bool(small))
`, { paths, facts, older: older || null, into: PACKED });
    if (done) await keepSnap(build);
    return done;
  },

  async builds({ project, facts }) {
    const list = await buildsOf(project), files = filesOf(facts);
    const { rows, stood } = await runPy(`
import json
from core import history
from core.session import here
json.dumps({"rows": history.rows(json.loads(ARGS)["entries"]), "stood": here.stood()}, ensure_ascii=False)
`, { entries: list.map(({ entry: { findings, ...rest } }) => rest) });
    const idOf = (x) => (x && list.find((b) => sameFiles(b.entry.files, x)) || { id: null }).id;
    return { builds: rows.map((r, i) => ({ ...r, id: list[i].id, snap: list[i].snap })), now: idOf(files), stood: idOf(stood) };
  },
  async forget({ project, id }) {
    await dropBuilds(id ? [id] : (await buildsOf(project)).map((b) => b.id));
    return true;
  },
  async track({ project, text }) {
    const list = (await buildsOf(project)).filter((b) => b.snap), files = await snapFiles(list.map((b) => b.id));
    const name = Object.fromEntries(list.map((b) => [b.id, b.entry.when]));
    const out = await runPy(`
import json
from core import history, snapshot
from core.session import here
a = json.loads(ARGS)
try:
    out = here.track(a["builds"], a["text"])
except (history.HistoryError, snapshot.SnapshotError) as err:
    out = {"error": str(err)}
json.dumps(out, ensure_ascii=False)
`, { builds: files.map((f) => ({ ...f, name: name[f.build] })), text });
    return { ...out, builds: files.length };
  },

  async compare({ a, b }) {
    return runPy(`
import json
from core.inventory import compare
x = json.loads(ARGS)
json.dumps(compare(x["a"], x["b"]), ensure_ascii=False)
`, { a, b });
  },
};

const ready = boot();

/* One command at a time, in the order asked. Commands wait here and there (cache, packages), and the test page asks
   while an inspection runs: a new set of files must not replace the old one in the middle of an answer. */
let line = ready.catch(() => {});
self.onmessage = (e) => {
  const { id, cmd, ...args } = e.data;
  line = line.then(async () => {
    try {
      await ready;
      post({ id, ok: true, result: await commands[cmd](args) });
    } catch (err) {
      post({ id, ok: false, error: String(err && err.message || err) });
    }
  });
};

ready.catch((err) => post({ type: "fatal", error: String(err && err.message || err) }));
