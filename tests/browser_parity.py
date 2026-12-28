#!/usr/bin/env python3
"""The browser must report what the terminal reports, field for field.

Builds the static site, puts the clean test set next to it, runs the
inspection once in the terminal and once in headless Chromium (the page
exactly as GitHub Pages serves it, Pyodide included) at both levels, and
compares the two issues.json with the tool's own `compare`.

    python tests/browser_parity.py [chromium | webkit | firefox]

Needs `pip install playwright` and `playwright install chromium` (or the other engine), and network
access for the Pyodide and HarfBuzz CDNs.
"""

import functools
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import build_site  # noqa: E402
import faults as planted  # noqa: E402
import fontkit as fk  # noqa: E402
import sketch  # noqa: E402
import ufokit as uk  # noqa: E402
from core import inventory  # noqa: E402
from core.inspection import run  # noqa: E402
from test_checks import DIGITS_TF, FEA_CLEAN, W, add_legacy_kern, features_font  # noqa: E402

RUN_IN_PAGE = """
async ([rels, level, preset, charsets]) => {
  const files = await Promise.all(rels.map(async (rel) =>
    ({ path: rel, buf: await (await fetch("/" + rel)).arrayBuffer() })));
  await window.checker.setTarget(files);
  window.checker.state.charsets = charsets || [];
  const out = await window.checker.runInspection({ attachments: false, level, preset });
  if (!out) throw new Error(document.querySelector("#insp-state").textContent);
  return JSON.stringify(out.issues);
}
"""


SHADOW = ("languagesystem DFLT dflt;\nlanguagesystem latn dflt;\nfeature kern {\n  pos [uni0041 uni0056] [uni0041 uni0056] -50;\n"
          "  subtable;\n  pos [uni0041 uni0054] [uni0054 uni0059] -30;\n} kern;\n")
BROKEN_IN_PAGE = """
async ([rel, level]) => {
  const buf = (await (await fetch("/" + rel)).arrayBuffer()).slice(0, 400);
  await window.checker.setTarget([{ path: "Desktop/Cut.ttf", buf }]);
  const out = await window.checker.runInspection({ attachments: false, level });
  if (!out) throw new Error(document.querySelector("#insp-state").textContent);
  return out.issues.issues.map((i) => i.check);
}
"""


# the test page: the same questions to core/bench.py here and there
BENCH_TEXT = "AVATAR To 0123 A\u0301 fi \U0001f600V"
BENCH = [("index", {}), ("features", {}), ("samples", {}), ("glyph", {"name": 0x41}), ("kerning", {"text": BENCH_TEXT}),
         ("feature_rows", {"tag": "tnum"}), ("before_after", {"text": BENCH_TEXT, "tag": "tnum"}), ("line", {"text": BENCH_TEXT}),
         ("outlines", {"names": [0x41, 0x56]}), ("hidden_pairs", {})]
BENCH_IN_PAGE = """
async ([rel, asks]) => {
  const c = window.checker, facts = c.state.results.inventory.files.find((f) => f.path === rel), out = [];
  for (const [fn, args] of asks) out.push(await c.call("bench", { fn, path: rel, facts, args }));
  return JSON.stringify(out);
}
"""


def bench_differences(page, paths):
    """Answers of the test page that differ between the browser and the terminal, for every font of the set."""
    from core import bench
    bad = []
    bench.reset()
    for path, rel in paths:
        if "Shadow" in rel:  # the two HarfBuzz versions part ways on a second glyph without a class
            continue
        facts = inventory.facts_for([(path, rel)])[0]
        if facts.get("error"):
            continue
        glyph = bench._open(path, facts).view.cmap.get  # names differ from font to font
        asks = [(fn, {k: glyph(v) if k == "name" else [glyph(c) for c in v] if k == "names" else v for k, v in args.items()}) for fn, args in BENCH]
        if facts.get("variation"):
            asks += [(fn, dict(args, location={"wght": 560})) for fn, args in asks if fn in ("glyph", "kerning", "line", "outlines", "before_after")]
        there = json.loads(page.evaluate(BENCH_IN_PAGE, [rel, asks]))
        here = json.loads(json.dumps([bench.call(fn, path, facts, args) for fn, args in asks]))
        bad += [f"{rel}: {fn}" for (fn, _), a, b in zip(asks, here, there) if a != b]
    return bad


def changes_differences(page, paths, folder):
    """The snapshot of the set, and the set against another build of it, given as a snapshot and as fonts: the browser against the terminal."""
    from core import changes, snapshot
    from core.fontview import FontView
    older = os.path.join(folder, "older")
    fk.family(os.path.join(older, "Family"), widths={"uni0042": 640}, fea=SHADOW)
    fk.variable(older, statics=False, bold_shapes={0x41: lambda pen: fk.box(pen, 660, left=40)})
    views = lambda found: [FontView(p, f) for (p, _), f in zip(found, inventory.facts_for(found))]
    before = inventory.collect([older])
    saved = json.loads(json.dumps(snapshot.take(views(before))))
    ask = """async ([saved, before]) => {
      const c = window.checker, now = { paths: c.state.target.map((f) => f.path), facts: c.state.results.inventory.files, issues: null };
      const files = await Promise.all(before.map(async ([path, url]) => ({ path, buf: await (await fetch(url)).arrayBuffer() })));
      const facts = (await c.call("inventory", { role: "previous", files })).files, fonts = { paths: files.map((f) => f.path), facts, issues: null };
      return { snapshot: await c.call("snapshot", now), changes: (await c.call("changes", { previous: { saved }, ...now })).result,
               "changes of fonts": (await c.call("changes", { previous: fonts, ...now })).result };
    }"""
    site = os.path.dirname(folder)
    in_browser = page.evaluate(ask, [saved, [[rel, "/" + os.path.relpath(p, site).replace(os.sep, "/")] for p, rel in before]])
    here = {"snapshot": snapshot.take(views(paths)), "changes": changes.compare(changes.Side(saved=saved), changes.Side(views(paths))),
            "changes of fonts": changes.compare(changes.Side(views(before)), changes.Side(views(paths)))}
    if not (here["changes"]["warnings"] and here["changes of fonts"]["warnings"]):
        return ["the test builds do not differ"]
    return [k for k in here if json.loads(json.dumps(here[k])) != in_browser[k]]


DEFECTS = {"counter_direction", "wrong_accent", "speck", "doubled", "not_emboldened", "bow_tie", "accent_touches", "no_width", "figure_width", "wide_space", "case_pair",
           "stored_bearing", "kern_sign", "kern_huge", "feature_missing", "figure_mixed", "figure_left_out", "double_space", "strikeout", "caret", "fixed_pitch", "average_width",
           "hinting", "base_lost", "mark_lost", "ligature_order"}


def clean_set(folder):
    fk.family(folder)
    fk.family(folder, name="Test Serif", ext=".otf")
    features_font(folder)
    fk.build(os.path.join(folder, "Web", "TestFeat-Regular.woff2"), family="Test Feat", chars=W + [0x301],
             widths={0x301: 0}, extra_glyphs=DIGITS_TF, fea=FEA_CLEAN, mutate=add_legacy_kern,
             flavor="woff2", post_names=False)
    fk.variable(folder)
    # kerning behind an earlier subtable
    fk.build(os.path.join(folder, "Desktop", "Shadow-Regular.ttf"), family="Shadow", fea=SHADOW)
    # sources: a designspace whose masters differ in places, one with everything a source can have wrong, one that cannot be read
    uk.project(folder, bold={"change": lambda gs: gs["uni0042"]["contours"][0].insert(1, (300, 0, "line")), "left": 30, "right": 570})
    uk.ufo(os.path.join(folder, "Sources", "Faulty.ufo"), family="Faulty", version=2, change=faults, info={"xHeight": None, "descender": 200},
           fea="feature ss01 { sub uni0041 by gone; } ss01;\n", kerning={"uni0041": {"uni0056": -40, "lost": -10}})
    uk.ufo(os.path.join(folder, "Sources", "Empty.ufo"), files={"glyphs/contents.plist": None})
    # the drawn family with two dozen defects in one style and one in the variable font: contours, kerning, features, tables, with their pictures
    here = os.path.join(folder, "Drawn")
    planted.plant_many(DEFECTS, sketch.family(here), "Bold", here)
    planted.plant_many({"width_only", "hvar", "instance_place"}, sketch.variable(here), None, here)
    # one broken font, so that findings, symptoms and menus are compared too, not only their absence
    fk.build(os.path.join(folder, "Desktop", "Broken-Regular.ttf"), family="Broken Sans With A Very Long Family Name",
             names={"version": "1.000"}, widths={0xA0: 400}, os2={"fsSelection": 0x40})


def faults(gs):
    gs["uni0042"].update(width=600.5, contours=[[(50, 0, "move"), (550, 0, "line"), (550, 700.25, "line")]])
    gs["uni0043"]["unicodes"].append(0x44)
    gs["uni0045"]["components"] = [("nothing", {})]
    gs["uni0301"]["anchors"] = [("_above", 0, 700)]


def handed_over(folder, base):
    """Every file under the folder, as a person's browser hands them to the page."""
    return sorted(os.path.relpath(os.path.join(r, f), base).replace(os.sep, "/") for r, _, fs in os.walk(folder) for f in fs)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder):
    handler = functools.partial(Quiet, directory=folder)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main():
    from playwright.sync_api import sync_playwright
    site = tempfile.mkdtemp(prefix="fontqa-site-")
    failed = False
    try:
        build_site.main(site)
        clean_set(os.path.join(site, "fonts"))
        paths = inventory.collect([os.path.join(site, "fonts")])
        rels = handed_over(os.path.join(site, "fonts"), site)
        server = serve(site)
        url = f"http://127.0.0.1:{server.server_address[1]}/web/"
        with sync_playwright() as pw:
            browser = getattr(pw, sys.argv[1] if len(sys.argv) > 1 else "chromium").launch()
            page = browser.new_page()
            page.on("pageerror", lambda err: print("page error:", err))
            page.goto(url)
            page.wait_for_function("document.body.innerText.includes('ready ·')", timeout=180_000)
            # (level, preset): full runs at both levels, and the selections that change what runs
            own = [{"name": "House Latin", "text": "A B C À É € U+0100-0101 Euro", "filename": None}]
            from core.charset_input import parse
            own_terminal = {c["name"]: parse(c["text"], c["filename"]) for c in own}
            for level, preset, sets in (("designer", None, None), ("engineer", None, None), ("engineer", "differences", None),
                                        ("designer", "glyphs", None), ("designer", None, own)):
                in_browser = json.loads(page.evaluate(RUN_IN_PAGE, [rels, level, preset, sets]))
                ots = {rel: "ok" for _, rel in paths}  # the browser loaded every font, which is its OTS verdict
                in_terminal = json.loads(json.dumps(run(paths, ots=ots, level=level, preset=preset, charsets=own_terminal if sets else None)))
                level = f"{level} / {preset or 'all'}{' + own set' if sets else ''}"
                res = inventory.compare(in_terminal, in_browser)
                n = len(in_browser["issues"])
                if res["same"]:
                    print(f"{level}: same as terminal ({len(in_browser['checks'])} checks, {n} issues)")
                else:
                    failed = True
                    print(f"{level}: {len(res['diffs'])} differences")
                    for d in res["diffs"][:20]:
                        print("  ", d["at"], "| terminal:", d["a"], "| browser:", d["b"])
            for level in ("designer", "engineer"):
                found = page.evaluate(BROKEN_IN_PAGE, [next(r for r in rels if r.endswith(".ttf")), level])
                if "file.readable" not in found:
                    failed = True
                print(f"{level}: a cut-off file is {'named' if 'file.readable' in found else 'NOT named'} in the browser")
            page.evaluate(RUN_IN_PAGE, [rels, "engineer", None, None])
            bad = bench_differences(page, paths)
            failed = failed or bool(bad)
            print("test page:", bad if bad else f"same answers as terminal ({len(BENCH)} questions, {len(paths) - 2} fonts and sources)")
            bad = changes_differences(page, paths, os.path.join(site, "previous"))
            failed = failed or bool(bad)
            print("changes:", f"differ from the terminal: {bad}" if bad else "same snapshot and same comparison as terminal")
            # the workbook is built on request, in the browser
            import base64, io
            import openpyxl
            xlsx = page.evaluate("async () => (await window.checker.call('xlsx', {issues: window.checker.state.report.issues})).xlsx")
            names = openpyxl.load_workbook(io.BytesIO(base64.b64decode(xlsx))).sheetnames
            if not {"Summary", "Issues", "Coverage", "Languages"} <= set(names):
                failed = True
                print("xlsx built in the browser lacks sheets:", names)
            else:
                print(f"xlsx built in the browser: {len(names)} sheets")
            # attachments: the check returns only their names, each page is built on request
            lazy = page.evaluate("""async ([rels]) => {
              const c = window.checker; c.state.busy = false;
              const out = await c.runInspection({ attachments: true, level: "engineer" });
              const r = { names: out.pages, built: {} };
              for (const n of out.pages) {
                const p = await c.call("page", { name: n, paths: c.state.target.map((f) => f.path), facts: c.state.results.inventory.files,
                  refs: [], title: out.issues.title, issues: out.issues });
                r.built[n] = p.html.length;
              }
              return r;
            }""", [rels])
            small = [n for n, size in lazy["built"].items() if size < 500]
            if not lazy["names"] or small:
                failed = True
                print("attachments:", "no pages" if not lazy["names"] else f"empty pages {small}")
            else:
                print(f"attachments built on request: {len(lazy['names'])} pages")
            browser.close()
        server.shutdown()
    finally:
        shutil.rmtree(site, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
