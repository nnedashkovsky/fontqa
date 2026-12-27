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
import fontkit as fk  # noqa: E402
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
    # one broken font, so that findings, symptoms and menus are compared too, not only their absence
    fk.build(os.path.join(folder, "Desktop", "Broken-Regular.ttf"), family="Broken Sans With A Very Long Family Name",
             names={"version": "1.000"}, widths={0xA0: 400}, os2={"fsSelection": 0x40})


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
        rels = [rel for _, rel in paths]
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
                ots = {rel: "ok" for rel in rels}  # the browser loaded every font, which is its OTS verdict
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
                found = page.evaluate(BROKEN_IN_PAGE, [rels[0], level])
                if "file.readable" not in found:
                    failed = True
                print(f"{level}: a cut-off file is {'named' if 'file.readable' in found else 'NOT named'} in the browser")
            page.evaluate(RUN_IN_PAGE, [rels, "engineer", None, None])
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
