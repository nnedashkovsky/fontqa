#!/usr/bin/env python3
"""A visitor's way through the page: drop fonts, read the verdict, move by keyboard, copy, filter, use a phone.

    python tests/page_walk.py [chromium | webkit | firefox] [--shots folder]

Uses the site as it is published and a font broken on purpose. With --shots it leaves pictures of the page and the
report (light, dark, phone), so a change of the look can be seen next to the previous one.
Needs what tests/browser_parity.py needs.
"""

import argparse
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

import build_site  # noqa: E402
from browser_parity import serve  # noqa: E402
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("browser", nargs="?", default="chromium", choices=("chromium", "webkit", "firefox"))
    ap.add_argument("--shots", help="folder for the pictures")
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright

    tmp = tempfile.mkdtemp(prefix="fontqa-walk-")
    try:
        site = os.path.join(tmp, "site")
        build_site.main(site)
        broken_font(tmp)
        server = serve(site)
        if args.shots:
            os.makedirs(args.shots, exist_ok=True)
        with sync_playwright() as p:
            browser = getattr(p, args.browser).launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900}, color_scheme="light")
            shot = lambda name: args.shots and page.screenshot(path=os.path.join(args.shots, f"{args.browser}-{name}.png"), full_page=name != "start")
            bad = walk(page, f"http://127.0.0.1:{server.server_address[1]}/web/", os.path.join(tmp, "Desktop", "Bad-Regular.ttf"), shot)
            browser.close()
        server.shutdown()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
