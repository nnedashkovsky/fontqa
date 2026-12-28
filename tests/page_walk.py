#!/usr/bin/env python3
"""A visitor's way through the page: drop fonts, read the verdict, move by keyboard, copy, filter, use a phone.

    python tests/page_walk.py [chromium | webkit | firefox] [--shots folder] [--only first | watched | dropped]

Uses the site as it is published and a font broken on purpose. With --shots it leaves pictures of the page and the
report (light, dark, phone), so a change of the look can be seen next to the previous one.
Needs what tests/browser_parity.py needs.
"""

import argparse
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

import build_site  # noqa: E402
from browser_parity import serve  # noqa: E402
import faults  # noqa: E402
import fontkit as fk  # noqa: E402
import sketch  # noqa: E402
import ufokit as uk  # noqa: E402
from test_bench import ALTS, KERNING, SWAPS  # noqa: E402
from test_checks import W, one  # noqa: E402
from test_report import broken_font  # noqa: E402

CATCH_COPY = """() => {
  window.__copied = null;
  try { Object.defineProperty(navigator, "clipboard", { value: { writeText: (t) => { window.__copied = t; return Promise.resolve(); } }, configurable: true }); } catch (e) {}
  document.execCommand = () => { window.__copied = window.__copied || document.activeElement.value || String(getSelection()); return true; };
}"""


def walk(page, url, font, shot):
    bad = []

    def expect(what, value):
        print("ok  " if value else "FAIL", what)
        if not value:
            bad.append(what)

    page.on("pageerror", lambda e: expect(f"no script error ({e})", False))
    page.goto(url)
    page.wait_for_function("document.body.innerText.includes('ready ·')", timeout=240_000)
    shot("start")
    page.click("[data-level=engineer]")
    page.set_input_files("#in-files", font)
    page.wait_for_selector("#report-frame", timeout=240_000)
    page.wait_for_timeout(1500)
    f = page.frame_locator("#report-frame")
    frame = page.query_selector("#report-frame").content_frame()
    opened = lambda: frame.evaluate("[...document.querySelectorAll('.issue[open]')].map((e) => e.id)")
    visible = lambda: frame.evaluate("[...document.querySelectorAll('.issue')].filter((e) => e.offsetParent).length")

    verdict = f.locator("text=Not ready").first.bounding_box()
    first = f.locator(".issue").first.bounding_box()
    expect("the verdict and the first finding are on the first screen (1280 × 900)", verdict and first and first["y"] < 900)
    shot("report")

    before = opened()
    f.locator(".issue>summary").first.focus()
    page.keyboard.press("ArrowDown")
    after = opened()
    expect("arrow down opens the next finding and closes this one", len(before) == len(after) == 1 and before != after)
    page.keyboard.press("ArrowUp")
    expect("arrow up goes back", opened() == before)

    frame.evaluate(CATCH_COPY)
    f.locator(".issue[open] .cp").first.click()
    page.wait_for_timeout(200)
    expect("Copy for Glyphs gives the text", frame.evaluate("window.__copied"))

    page.evaluate("scrollTo(0, 0)")
    f.locator("#q").fill("extremes")
    page.wait_for_timeout(300)
    few = visible()
    f.locator("#q").fill("")
    page.wait_for_timeout(300)
    expect("search narrows the list and gives it back", 0 < few < visible())

    page.focus("#tab-report")
    page.keyboard.press("ArrowRight")
    expect("the tabs move by arrows", page.evaluate("document.activeElement.id") == "tab-inventory" and page.is_visible("#inventory"))
    page.click("#inventory button")
    expect("the facts of a file open", page.is_visible("#drawer"))
    page.keyboard.press("Escape")
    expect("and close by Esc", not page.is_visible("#drawer"))
    page.click("#tab-report")

    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(500)
    expect("nothing sticks out on a phone", page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    shot("phone")
    page.set_viewport_size({"width": 1280, "height": 900})
    page.emulate_media(color_scheme="dark")
    page.wait_for_timeout(300)
    shot("dark")
    return bad


def walk_bench(page, fonts, shot):
    """The test page: from a finding to the glyphs and back, and what each view says about fonts whose tables are known."""
    bad = []

    def expect(what, value):
        print("ok  " if value else "FAIL", what)
        if not value:
            bad.append(what)

    view = lambda name: page.click(f"#tp-nav [data-view={name}]")
    page.on("pageerror", lambda e: expect(f"no script error ({e})", False))
    page.emulate_media(color_scheme="light")
    page.click("#tab-report")
    f = page.frame_locator("#report-frame")
    f.locator("[data-check='outline.extrema']").first.evaluate("b => { b.closest('.issue').open = true; b.click(); }")
    page.wait_for_selector("#gl-one .gl-big")
    expect("a finding opens its glyphs on the test page", page.is_visible("#gl-found") and page.locator("#gl-grid .gcell").count() < 30)
    about = page.locator("#gl-one [data-finding]").first
    back = about.get_attribute("data-finding")
    about.click()
    page.wait_for_timeout(400)
    expect("and the glyph leads back to the finding", page.is_visible("#report-frame") and
           f.locator(".issue[open]").evaluate_all("x => x.map((d) => d.id)") == [back])

    page.uncheck("#opt-auto")
    page.set_input_files("#in-files", fonts)
    page.wait_for_function("document.querySelectorAll('#tp-style option').length === 4", timeout=60_000)
    # without a report there are no tabs: the test page stands on the page itself
    expect("the test page needs no inspection", page.is_visible("#tp-wf"))
    page.check("#tp-wf")
    expect("the waterfall shows sizes", page.locator(".wf").count() > 9)
    page.uncheck("#tp-wf")

    view("glyphs")
    page.select_option("#tp-style", label="Bench Sans Regular")
    page.fill("#gl-q", "U+0041")
    page.wait_for_function("document.querySelector('#gl-n').textContent.startsWith('1 of')")
    page.wait_for_selector("#gl-one .gl-big[aria-label='uni0041']")
    page.fill("#gl-q", "f")
    page.wait_for_selector("#gl-grid [data-g='uni0066_uni0069']")
    page.click("#gl-grid [data-g='uni0066_uni0069']")
    page.wait_for_selector("#gl-one .gl-big[aria-label='uni0066_uni0069']")
    expect("a ligature tells what makes it", "Made by" in page.inner_text("#gl-one") or "MADE BY" in page.inner_text("#gl-one"))
    shot("bench-glyphs")

    view("features")
    page.fill("#tp-text", "Hfi")
    page.click("#ft-tags [data-tag=liga]")
    page.wait_for_selector(".ft-swaps .swap")
    expect("a feature shows what it replaced", "uni0066 + uni0069 → uni0066_uni0069" in page.inner_text(".ft-swaps"))
    shot("bench-features")

    view("kerning")
    page.fill("#tp-text", "AV AW To")
    page.wait_for_function("document.querySelectorAll('.kr tbody tr').length === 3")
    rows = page.locator(".kr tbody tr").all_inner_texts()
    expect("kerning gives the value, the rule and the value that never applies",
           "−80" in rows[0] and "This pair" in rows[0] and "−50 in lookup" in rows[0] and "Classes" in rows[1])
    shot("bench-kerning")

    view("variable")
    page.wait_for_selector(".vr-inst button")
    page.locator(".vr-inst button").last.click()
    page.wait_for_selector(".vr-inst button.on:last-child")
    expect("an instance is laid over the static of its name", "equally long" in page.inner_text("#vr-body"))
    shot("bench-variable")
    page.set_viewport_size({"width": 390, "height": 844})
    for name in ("text", "glyphs", "features", "kerning", "variable"):
        view(name)
        page.wait_for_timeout(300)
        expect(f"{name}: nothing sticks out on a phone", page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        shot(f"bench-phone-{name}")
    return bad


def walk_source(page, project, shot):
    """A designspace folder, picked as a person would: findings of the source, its glyphs and its kerning on the test page."""
    bad = []

    def expect(what, value):
        print("ok  " if value else "FAIL", what)
        if not value:
            bad.append(what)

    page.set_viewport_size({"width": 1280, "height": 900})
    page.evaluate("document.querySelector('#opt-auto').checked = true; document.querySelector('#report-frame')?.remove()")
    page.set_input_files("#in-dir", project)
    page.wait_for_selector("#report-frame", state="attached", timeout=240_000)
    page.click("#tab-report")
    page.wait_for_timeout(1000)
    f = page.frame_locator("#report-frame")
    expect("a designspace is two sources, the masters", page.evaluate("window.checker.state.target.map((f) => f.path.split('/').pop()).join()") == "TestSource-Bold.ufo,TestSource-Regular.ufo")
    expect("the browser draws with the scratch fonts", page.evaluate("window.checker.state.target.every((f) => f.face)"))
    issue = f.locator(".issue", has_text="cannot be interpolated").first
    expect("the finding names the glyph that does not match", issue.count() and "uni0042" in issue.inner_text())
    shot("source-report")
    page.click("#tab-testpage")
    page.click("[data-view=glyphs]")
    page.fill("#gl-q", "ss01")
    page.wait_for_timeout(800)
    expect("glyphs of the source are found by name", page.locator("#gl-grid button").count() == 1)
    page.click("[data-view=kerning]")
    page.fill("#tp-text", "AVOVA")
    page.wait_for_timeout(1500)
    expect("kerning of the source is explained", "-60" in page.inner_text("#kr-body").replace("−", "-"))
    shot("source-kerning")
    return bad


def walk_changes(page, old, new, shot):
    """This build against the previous one, given as fonts and as a snapshot saved on the page."""
    bad = []

    def expect(what, value):
        print("ok  " if value else "FAIL", what)
        if not value:
            bad.append(what)

    page.evaluate("document.querySelector('#report-frame')?.remove()")
    page.set_input_files("#in-files", new)
    page.wait_for_selector("#report-frame", state="attached", timeout=240_000)
    page.click("#tab-changes")
    page.set_input_files("#in-old-files", old)
    page.wait_for_selector("#changes-frame", timeout=120_000)
    page.wait_for_timeout(800)
    f = page.frame_locator("#changes-frame")
    expect("a changed width moves text", f.locator(".warn-row", has_text="Advance widths changed").count() == 1)
    expect("old and new are laid over each other", f.locator(".draw figure path").count() == 2)
    expect("the findings of both builds stand side by side", f.locator("section", has_text="Findings of the inspection").locator("details").count() >= 1)
    expect("the frame is as tall as the comparison", page.evaluate("document.querySelector('#changes-frame').offsetHeight") > 900)
    shot("changes")
    page.set_viewport_size({"width": 390, "height": 800})
    page.wait_for_timeout(400)
    expect("nothing sticks out on a phone", page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    page.set_viewport_size({"width": 1280, "height": 900})
    with page.expect_download() as d:
        page.click("#ch-save")
    saved = os.path.join(os.path.dirname(new), "build.fontqa.json")
    d.value.save_as(saved)
    page.set_input_files("#in-old-files", saved)
    page.wait_for_function("document.querySelector('#ch-state').innerText.startsWith('0 of 1')", timeout=120_000)
    expect("a build does not differ from its own snapshot", page.frame_locator("#changes-frame").locator(".vt").inner_text() == "Nothing changed in the fonts")
    page.set_input_files("#in-old-files", {"name": "other.json", "mimeType": "application/json", "buffer": b"{}"})
    page.wait_for_function("document.querySelector('#ch-state').innerText.includes('not a build snapshot')", timeout=60_000)
    expect("another file is refused in words", True)
    return bad


# a folder of the browser's own file system in the place of one on the disk: its handles are of the same kind
EXPORT = """async ([url, names]) => {
  const dir = await (await navigator.storage.getDirectory()).getDirectoryHandle("Exports", { create: true });
  for (const name of names) {
    const out = await (await dir.getFileHandle(name, { create: true })).createWritable();
    await out.write(await (await fetch(url + name)).arrayBuffer());
    await out.close();
  }
  window.showDirectoryPicker = async () => dir;
}"""


def exports(site):
    """Three exports of a drawn family: with a defect, with another one in its place, and sound. Returns {folder: [file names]}."""
    first = sketch.family(os.path.join(site, "exports", "sound"))
    for name, defects in (("one", ("doubled", "figure_left_out")), ("two", ("doubled", "kern_lost", "brackets"))):
        folder = os.path.join(site, "exports", name)
        os.makedirs(folder)
        for path, rel in faults.plant_many(defects, first, "Bold", folder):
            if not os.path.samefile(os.path.dirname(path), folder):
                shutil.copy(path, os.path.join(folder, rel))
    return {n: sorted(os.listdir(os.path.join(site, "exports", n))) for n in ("one", "two", "sound")}


def walk_daily(page, url, site, made, watched, shot):
    """A day of work: export, look, decide, export again. `watched`: the browser lets a page watch a folder; else it is dropped again."""
    bad = []

    def expect(what, value):
        print("ok  " if value else "FAIL", what)
        if not value:
            bad.append(what)

    page.on("pageerror", lambda e: expect(f"no script error ({e})", False))
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(url)
    page.wait_for_function("document.body.innerText.includes('ready ·')", timeout=240_000)
    page.evaluate("Object.assign(window.checker.watcher, { every: 300, told: 300, settle: 400, patience: 800 })")
    f = page.frame_locator("#report-frame")
    issue = lambda check: f.locator(f".issue[data-rule='{check}']")

    def export(name):
        if watched:
            page.evaluate(EXPORT, [f"/exports/{name}/", made[name]])
        else:  # the same folder name each time, as a person drops it
            here = os.path.join(os.path.dirname(site), "Exports")
            shutil.rmtree(here, ignore_errors=True)
            shutil.copytree(os.path.join(site, "exports", name), here)
            page.set_input_files("#in-dir", here)

    # ---- the first export
    page.click("[data-level=engineer]")
    export("one")
    if watched:
        page.click("#pick-dir")
    page.wait_for_selector("#report-frame", timeout=240_000)
    issue("outline.stray").first.wait_for(timeout=60_000)
    if watched:
        expect("the folder is watched", page.is_visible("#watch") and page.inner_text("#watch-name") == "Exports" and page.is_checked("#opt-watch"))
    expect("nothing is called new in the first build", not f.locator(".nw").count() and not f.locator(".sn").count())

    # ---- a decision
    issue("outline.stray").first.evaluate("d => { document.querySelectorAll('.issue[open]').forEach((x) => { x.open = false; }); d.open = true; }")
    fixes = int(f.locator(".vc .fix").first.inner_text())
    issue("outline.stray").first.locator(".db input").fill("a shadow of the logo")
    issue("outline.stray").first.locator("[data-d=accept]").click()
    f.locator(".settled .issue[data-rule='outline.stray']").wait_for(state="attached", timeout=30_000)
    expect("an accepted finding leaves the counts", int(f.locator(".vc .fix").first.inner_text()) == fixes - 1)
    expect("the next finding is open in its place", f.locator(".issue[open]").count() == 1 and f.locator(".settled .issue[open]").count() == 0)
    expect("the page says what was done", "Accepted" in page.inner_text("#toast"))
    page.click("#toast button")
    f.locator(".cause > .issue[data-rule='outline.stray']").first.wait_for(timeout=30_000)
    page.wait_for_function("!document.querySelector('#report-next')")
    expect("and takes it back", not f.locator(".settled").count())
    issue("outline.stray").first.locator("summary").first.focus()
    page.keyboard.press("a")
    f.locator(".settled .issue[data-rule='outline.stray']").wait_for(state="attached", timeout=30_000)
    page.wait_for_function("!document.querySelector('#report-next')")
    expect("A on the keyboard accepts too", "1 settled" in page.text_content("#dec-count"))
    shot("daily-decided")

    # ---- the second export: one style has changed
    page.wait_for_function("document.querySelector('#builds').dataset.measured === '1'", timeout=60_000)  # a build is measured when the page has nothing else to do
    page.click("#tab-inventory")
    export("two")
    page.wait_for_function("document.title.includes('new')", timeout=60_000)
    expect("the tab stays where it was", page.is_visible("#inventory") and not page.is_visible("#report-view"))
    page.click("#tab-report")
    page.wait_for_function("!document.querySelector('#report-next')")
    head = f.locator(".sn").first.inner_text()
    expect("the report says what the build brought", "1 file changed (" in head and "2 new" in head and "1 gone" in head)
    expect("the new finding is marked", issue("layout.kern_family").locator(".nw").first.inner_text() == "new")
    expect("the decision holds in the next build", f.locator(".settled .issue[data-rule='outline.stray']").count() == 1)
    shot("daily-new")

    # ---- one style is not like the others
    page.click("#tab-testpage")
    page.click("#tp-nav [data-view=family]")
    page.wait_for_selector("#fm-body tr[data-row] td.odd svg", timeout=60_000)
    page.wait_for_function("document.querySelectorAll('#fm-body .fm-large .fm-row svg').length === 4", timeout=60_000)
    rows, large = page.locator("#fm-body tr[data-row]"), page.locator("#fm-body .fm-large .fm-row > div")
    expect("every style is a column, the light before the heavy", [h.split()[0] for h in page.locator("#fm-body thead th").all_inner_texts()[1:5]] == ["Light", "Regular", "Bold", "Black"])
    expect("a glyph that differs in one style is a row, the odd drawing marked", rows.first.locator("td.odd").count() == 1 and "higher" in rows.first.inner_text())
    expect("it stands large under its row, with the numbers", "higher" in large.nth(2).inner_text() and "·" in large.nth(0).inner_text())
    expect("what was accepted is left out", "there twice" not in page.inner_text("#fm-body"))
    few = rows.count()
    page.click("#fm-body [data-more]")
    expect("the rest of the rows come on demand", rows.count() > few)
    rows.first.locator(".fm-open").focus()
    page.keyboard.press("ArrowDown")
    page.wait_for_function("document.querySelectorAll('#fm-body .fm-large .fm-row svg').length === 4")
    expect("the arrows walk the rows", rows.nth(1).get_attribute("class") == "on" and page.evaluate("document.activeElement.closest('tr').dataset.row") == "1")
    page.fill("#fm-q", "To")
    page.press("#fm-q", "Enter")
    page.wait_for_function("document.querySelectorAll('#fm-one .fm-row svg').length === 4")
    expect("a pair is asked for and shown with its kerning in every style", 
           page.locator("#fm-one .fm-row > div").evaluate_all("x => x.map((d) => d.querySelector('small').textContent)") == ["−60", "−60", "0", "−60"])
    shot("daily-family")
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(300)
    expect("family: nothing sticks out on a phone", page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    shot("daily-phone-family")
    page.set_viewport_size({"width": 1280, "height": 900})
    page.locator("#fm-body [data-glyphs]").first.click()
    page.wait_for_selector("#gl-one .gl-big")
    expect("a row leads to its glyphs", page.locator("#gl-grid .gcell").count() == 2)
    page.click("#tp-nav [data-view=family]")
    page.locator("#fm-body [data-finding]").first.click()
    page.wait_for_timeout(400)
    expect("and to the finding it comes from", page.is_visible("#report-frame") and f.locator(".issue[open]").evaluate_all("x => x.map((d) => d.dataset.rule)") == ["glyphs.brackets"])

    # ---- the builds
    f.locator(".chg").click()
    page.wait_for_selector("#changes-frame", timeout=120_000)
    expect("the report leads to what changed in the fonts", page.is_visible("#changes") and page.frame_locator("#changes-frame").locator(".warn-row", has_text="erning").count() >= 1)
    expect("both builds are in the list", page.locator(".bl-row").count() == 2 and page.locator(".bl-row.here").count() == 1)
    page.wait_for_function("!document.querySelector('#bl-find').hidden", timeout=60_000)
    page.fill("#bl-q", "Tc")
    page.click("#bl-find button")
    page.wait_for_selector(".bl-step, #bl-found p:not(.muted)", timeout=30_000)
    expect("the history of a pair says when it was lost", "kerning -60 → 0" in page.inner_text("#bl-found") and "Bold" in page.inner_text("#bl-found"))
    shot("daily-builds")
    page.fill("#bl-q", "ABC")
    page.click("#bl-find button")
    page.wait_for_selector("#bl-found .note")
    expect("a question that is no glyph is answered in words", "one character or two" in page.inner_text("#bl-found"))

    # ---- a rule off, a limit
    page.click("#tab-report")
    issue("layout.kern_family").first.evaluate("d => d.open = true")
    issue("layout.kern_family").first.locator("[data-d=off]").click()
    page.wait_for_function("document.querySelector('#dec-count').textContent.includes('1 rule off')", timeout=30_000)
    f.locator("section", has_text="Switched off for this project").first.wait_for(state="attached", timeout=60_000)
    page.wait_for_function("!document.querySelector('#report-next')")
    expect("a rule switched off is not run", not issue("layout.kern_family").count())
    page.evaluate("document.querySelector('#setup').open = true; document.querySelector('#decided').open = true")
    page.click("#dec-list [data-on]")
    issue("layout.kern_family").first.wait_for(state="attached", timeout=60_000)
    expect("and on again it runs", "rule off" not in page.text_content("#dec-count"))
    page.fill("[data-limit='outline.extrema']", "10")
    page.press("[data-limit='outline.extrema']", "Tab")
    page.wait_for_function("document.querySelector('#dec-count').textContent.includes('1 limit')", timeout=30_000)
    f.locator(".verdict", has_text="limits of its own").wait_for(timeout=60_000)
    shot("daily-project")

    # ---- the file beside the fonts
    if watched:
        page.click("#dec-save")
        page.wait_for_function("document.querySelector('#toast').innerText.includes('Saved into Exports')")
        kept = page.evaluate("""async () => {
          const dir = await (await navigator.storage.getDirectory()).getDirectoryHandle("Exports");
          return JSON.parse(await (await (await dir.getFileHandle("fontqa-decisions.json")).getFile()).text());
        }""")
    else:
        with page.expect_download() as d:
            page.click("#dec-save")
        kept = json.loads(open(d.value.path(), encoding="utf-8").read())
    expect("the decisions are a file", [x["check"] for x in kept["decisions"]] == ["outline.stray"] and kept["limits"] == {"outline.extrema": 10})

    # ---- a file out of the set and back
    page.click("#tab-inventory")
    page.locator("#inventory .chip").first.click()
    page.click("#dr-out")
    page.wait_for_function("window.checker.state.target.length === 3", timeout=30_000)
    page.click("#toast button")
    page.wait_for_function("window.checker.state.target.length === 4", timeout=30_000)
    page.wait_for_function("!window.checker.state.busy")
    page.click("#tab-changes")
    page.wait_for_function("document.querySelectorAll('.bl-row').length", timeout=30_000)
    expect("a set with a file taken out is no build", page.locator(".bl-row").count() == 2)

    # ---- settings as a link
    page.evaluate(CATCH_COPY)
    page.evaluate("document.querySelector('#setup').open = true")
    page.click("#copy-link")
    page.wait_for_function("window.__copied")
    link = page.evaluate("window.__copied")
    expect("the link has the settings and no name", "level=engineer" in link and "limit=outline.extrema:10" in link and "ketch" not in link)

    # ---- the next day
    page.goto("about:blank")
    page.goto(link)
    page.wait_for_function("document.body.innerText.includes('ready ·')", timeout=240_000)
    page.evaluate("Object.assign(window.checker.watcher, { every: 300, told: 300, settle: 400, patience: 800 })")
    if watched:
        page.wait_for_selector("#pick-last:not([hidden])")
        expect("the folder is one click away", page.inner_text("#pick-last") == "Open Exports again")
        page.click("#pick-last")
    else:
        export("two")
    page.wait_for_selector("#report-frame", timeout=240_000)
    f.locator(".settled .issue[data-rule='outline.stray']").wait_for(state="attached", timeout=60_000)
    expect("the decisions are still there", "1 settled" in page.text_content("#dec-count") and "1 limit" in page.text_content("#dec-count"))
    page.click("#tab-changes")
    page.wait_for_function("document.querySelectorAll('.bl-row').length === 2", timeout=30_000)
    page.locator(".bl-row [data-with]").first.click()
    page.wait_for_selector("#changes-frame", timeout=120_000)
    expect("a build of yesterday is compared by its measurements", "changed" in page.inner_text("#ch-state"))
    export("sound")
    page.wait_for_function("document.title.startsWith('all fine') || document.title.includes('to confirm') || document.title.includes('to fix')", timeout=60_000)
    page.wait_for_function("document.querySelectorAll('.bl-row').length === 3", timeout=60_000)
    page.wait_for_function("document.querySelector('#ch-state').innerText.includes('changed')", timeout=60_000)
    page.click("#tab-report")
    page.wait_for_function("!document.querySelector('#report-next')")
    expect("what is mended is called gone", "gone" in f.locator(".sn").first.inner_text())
    shot("daily-mended")
    page.set_viewport_size({"width": 390, "height": 844})
    for tab in ("report", "changes"):
        page.click(f"#tab-{tab}")
        page.wait_for_timeout(300)
        expect(f"{tab}: nothing sticks out on a phone", page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        shot(f"daily-phone-{tab}")
    page.set_viewport_size({"width": 1280, "height": 900})
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("browser", nargs="?", default="chromium", choices=("chromium", "webkit", "firefox"))
    ap.add_argument("--shots", help="folder for the pictures")
    ap.add_argument("--only", choices=("first", "watched", "dropped"), help="a part of the walk: a first visit, or a day of work with the folder watched or dropped again")
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright

    tmp = tempfile.mkdtemp(prefix="fontqa-walk-")
    try:
        site = os.path.join(tmp, "site")
        build_site.main(site)
        broken_font(tmp)
        bench = os.path.join(tmp, "bench")
        fonts = [one(bench, "Bench-Regular.ttf", family="Bench Sans", chars=W, extra_glyphs=ALTS, fea=KERNING + SWAPS.split("\n", 2)[2])]
        fonts += fk.variable(bench)
        project = uk.project(os.path.join(tmp, "ufo"), bold={"change": lambda gs: gs["uni0042"]["contours"][0].insert(1, (300, 0, "line"))})
        builds = [one(os.path.join(tmp, "old"), family="Test Sans"),
                  one(os.path.join(tmp, "new"), family="Test Sans", widths={"uni0042": 640}, shapes={"uni0041": lambda pen: fk.box(pen, 730)})]
        server = serve(site)
        if args.shots:
            os.makedirs(args.shots, exist_ok=True)
        with sync_playwright() as p:
            browser = getattr(p, args.browser).launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900}, color_scheme="light")
            shot = lambda name: args.shots and page.screenshot(path=os.path.join(args.shots, f"{args.browser}-{name}.png"), full_page=name != "start")
            url, bad = f"http://127.0.0.1:{server.server_address[1]}/web/", []
            if args.only in (None, "first"):
                bad += walk(page, url, os.path.join(tmp, "Desktop", "Bad-Regular.ttf"), shot)
                bad += walk_bench(page, fonts, shot)
                bad += walk_source(page, project, shot)
                bad += walk_changes(page, *builds, shot)
            made = exports(site) if args.only != "first" else None
            for watched in (True, False) if args.browser == "chromium" else (False,):  # only Chrome and its relatives let a page watch a folder
                if args.only in (None, "watched" if watched else "dropped"):
                    print("a watched folder" if watched else "the folder dropped again")
                    page = browser.new_context(viewport={"width": 1280, "height": 900}, color_scheme="light").new_page()  # nothing is remembered yet
                    bad += walk_daily(page, url, site, made, watched, shot)
            browser.close()
        server.shutdown()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
