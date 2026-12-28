"""The builds of a project one after another: what is new, what is gone, and where a glyph changed (core/history.py)."""

import datetime
import json
import os
import shutil
import subprocess
import sys

import pytest
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]

from core import decisions, history as h, inventory, snapshot  # noqa: E402
from core.fontview import FontView  # noqa: E402
from core.inspection import run  # noqa: E402
from core.report_html import render  # noqa: E402
import faults  # noqa: E402
import sketch  # noqa: E402

ROOT = os.path.dirname(HERE)
DAY, LATER = "2026-12-01", "2026-12-28"


@pytest.fixture(scope="module")
def sound(tmp_path_factory):
    return sketch.family(str(tmp_path_factory.mktemp("sound")))


def build(sound, folder, *what, style="Bold"):
    folder.mkdir(exist_ok=True)
    for path, rel in faults.plant_many(what, sound, style, str(folder)):
        if not os.path.samefile(os.path.dirname(path), folder):  # the ones without a defect are where they were
            shutil.copy(path, folder / rel)
    return [(str(folder / os.path.basename(p)), os.path.basename(p)) for p in sorted(sound)]


def look(paths, before=None, day=DAY, **how):
    r = run(paths, today=day, before=before, **how)
    return r, h.entry(r, day + " 10:00")


def checks(result, ids):
    return {next(i["check"] for i in result["issues"] if i["id"] == x) for x in ids}


def test_new_and_gone_findings_are_told_from_the_ones_that_stay(sound, tmp_path):
    first, before = look(build(sound, tmp_path / "a", "doubled", "figure_left_out"))
    now, entry = look(build(sound, tmp_path / "b", "doubled", "kern_lost"), before, LATER)
    x = now["since"]
    assert checks(now, x["new"]) == {"layout.kern_family"} and not x["more"] and {g["check"] for g in x["gone"]} == {"layout.alternates"}
    assert x["files"]["changed"] and not x["files"]["added"] and not x["files"]["gone"] and x["core"] is None and not x["unasked"]
    same = next(i for i in now["issues"] if i["check"] == "outline.stray")
    assert same["since"] is None and same["first_seen"] == DAY
    assert next(i for i in now["issues"] if i["check"] == "layout.kern_family")["first_seen"] == LATER
    assert next(f for f in entry["findings"] if f["check"] == "outline.stray")["first"] == DAY
    page = render(now)
    assert "<b class='fix'>1</b> new" in page and "<b class='okc'>1</b> gone" in page and "What is gone" in page and "first seen 2026-12-01" in page


def test_a_finding_that_grew_says_by_what(sound, tmp_path):
    first, before = look(build(sound, tmp_path / "a", "doubled"))
    now, _ = look(build(sound, tmp_path / "b", "doubled", style="Light"), before)
    x = now["since"]
    assert checks(now, x["more"]) == {"outline.stray"} and not x["new"]
    assert next(i for i in now["issues"] if i["check"] == "outline.stray")["since"] == {"state": "more", "more": {"Light": ["H"]}}
    assert "New since the last build: <b>Light</b>: H" in render(now)


def test_only_what_both_builds_asked_is_compared(sound, tmp_path):
    paths = build(sound, tmp_path / "a", "doubled")
    _, before = look(paths, only=["outline."])
    now, _ = look(build(sound, tmp_path / "b", "doubled", "kern_lost"), before)
    assert not now["since"]["new"] and now["since"]["unasked"] == sum(not i["check"].startswith("outline.") for i in now["issues"])
    # fewer styles than before: what was found in the others is not "gone"
    _, before = look(build(sound, tmp_path / "a", "doubled"))
    alone, _ = look([(p, os.path.basename(p)) for p in sound if "Regular" in p], before)
    assert not any(g["check"] == "outline.stray" for g in alone["since"]["gone"])


def test_a_newer_tool_says_so(sound, tmp_path):
    _, before = look(build(sound, tmp_path / "a"))
    now, _ = look(build(sound, tmp_path / "b", "doubled"), {**before, "core": "0.1.0"})
    assert now["since"]["core"] == "0.1.0" and "That report was made by Font QA 0.1.0" in render(now)


def test_what_was_settled_is_no_news_when_it_goes(sound, tmp_path):
    first, _ = look(build(sound, tmp_path / "a", "doubled"))
    data = decisions.decide(decisions.empty(), next(i for i in first["issues"] if i["check"] == "outline.stray"), "accept")
    _, before = look(build(sound, tmp_path / "a", "doubled"), decided=data)
    now, _ = look([(p, os.path.basename(p)) for p in sound], before)
    assert [g["settled"] for g in now["since"]["gone"]] == [True] and "No finding came or went" in render(now)


def test_a_renamed_folder_is_the_same_set_of_files(sound, tmp_path):
    named = lambda paths, top: [(p, f"{top}/{os.path.basename(p)}") for p, _ in paths]
    _, before = look(named(build(sound, tmp_path / "a", "doubled"), "Acme 1.1"))
    now, _ = look(named(build(sound, tmp_path / "b", "doubled", "kern_lost"), "Acme 1.2"), before)
    files = now["since"]["files"]
    assert files == {"changed": ["SketchSans-Bold.ttf"], "added": [], "gone": []} and "Bold" in render(now)


def test_one_build_looked_at_twice_stays_one(sound, tmp_path):
    paths = build(sound, tmp_path / "a", "doubled", "kern_lost")
    _, one = look(paths, only=["outline."])
    _, two = look(paths, only=["layout."], day=LATER)
    data = h.add(h.add(None, one), two)
    assert len(data["builds"]) == 1
    both = data["builds"][0]
    assert both["when"] == one["when"] and {f["check"].split(".")[0] for f in both["findings"]} == {"outline", "layout"}
    assert set(both["ran"]) == set(one["ran"]) | set(two["ran"])
    assert h.add({"builds": [{**one, "core": "0.1.0"}]}, two)["builds"][0]["findings"] == two["findings"]  # what an older tool found is let go
    facts = inventory.facts_for(paths)
    assert h.previous(data, facts) is None
    other = inventory.facts_for(build(sound, tmp_path / "b", "speck"))
    assert h.previous(data, other) is both


def test_old_builds_keep_their_findings_without_the_glyphs(sound, tmp_path):
    _, one = look(build(sound, tmp_path / "a", "doubled"))
    data = None
    for n in range(h.KEEP + 5):
        data = h.add(data, {**one, "files": {"a.ttf": str(n)}})
    assert len(data["builds"]) == h.KEEP and data["builds"][-1]["findings"][0]["seen"] and not data["builds"][0]["findings"][0]["seen"]
    assert h.check(json.loads(json.dumps(data))) == data
    with pytest.raises(h.HistoryError):
        h.check({"schema": "fontqa/build 1"})


def test_the_date_of_a_build_is_that_of_its_newest_file(sound, tmp_path):
    paths = build(sound, tmp_path / "a")
    font = TTFont(paths[0][0], recalcTimestamp=False)
    font["head"].modified = int((datetime.datetime(2027, 1, 4) - snapshot.EPOCH).total_seconds())
    font.save(paths[0][0])
    assert run(paths, today=DAY)["made"] == "2027-01-04 00:00"


# ------------------------------------------------------------------ one glyph through the builds

def snap(paths):
    facts = inventory.facts_for(paths)
    return json.loads(json.dumps(snapshot.take([FontView(p, f) for (p, _), f in zip(paths, facts)])))


@pytest.fixture(scope="module")
def three(sound, tmp_path_factory):
    top = tmp_path_factory.mktemp("builds")
    start = snap([(p, os.path.basename(p)) for p in sound])
    return [("1.0", start), ("1.1", snap(build(sound, top / "b", "kern_lost", "figure_width"))), ("1.2", snap(build(sound, top / "c", "kern_lost", "figure_width", "doubled")))]


def test_the_history_of_a_glyph_and_of_a_pair(three):
    says = lambda text: [(x["build"], x["style"], x["said"]) for x in h.track(three, text)]
    name = next(n for n, g in three[0][1]["styles"][0]["glyphs"].items() if ord("H") in g[0])
    assert says("H") == [("1.2", "Sketch Sans Bold", "redrawn")] == says("U+0048") == says("/" + name)
    pair = says("Tc")
    assert pair == says("T c") == says("U+0054 U+0063") and [(b, s) for b, s, _ in pair] == [("1.1", "Sketch Sans Bold")] and pair[0][2].endswith("→ 0")
    figures = [x for c in "0123456789" for x in says(c)]
    assert len(figures) == 1 and figures[0][2].startswith("width ")
    assert says("W") == [] and says("漢") == []
    assert h.track(three, "H")[0]["before"] == "1.1"


def test_styles_that_come_and_go(three):
    without = lambda snap, word: {**snap, "styles": [s for s in snap["styles"] if word not in s["label"]]}
    found = h.track([("1.0", without(three[0][1], "Black")), ("1.1", three[1][1]), ("1.2", without(three[2][1], "Light"))], "W")
    assert [(x["build"], x["style"], x["said"]) for x in found] == [("1.1", "Sketch Sans Black", "the style is new"), ("1.2", "Sketch Sans Light", "the style is gone")]


def test_what_each_build_brought(three):
    one, two = h.steps(three)
    assert (one["from"], one["to"], one["styles"], one["changed"]) == ("1.0", "1.1", 4, 1) and one["pairs"] and one["widths"] == 1 and not one["redrawn"]
    assert two["changed"] == 1 and two["redrawn"] == 1 and not two["pairs"]


@pytest.mark.parametrize("text", ["", "ABC", "  "])
def test_a_search_for_nothing_or_too_much_is_refused(text):
    with pytest.raises(h.HistoryError):
        h.parse(text)


def test_what_is_looked_for_is_read_as_people_write_it():
    assert h.parse("Ж") == ("glyph", "Ж") and h.parse(" u+0416 ") == ("glyph", "Ж") and h.parse("/zero.tf") == ("glyph", "/zero.tf")
    assert h.parse("AV") == h.parse("A V") == h.parse("U+0041V") == ("pair", "A", "V") and h.parse("/A /V.ss01") == ("pair", "/A", "/V.ss01")


def test_the_terminal(sound, tmp_path):
    shell = lambda *args: subprocess.run([sys.executable, "-W", "ignore", "-m", "core", *map(str, args)], cwd=tmp_path, env={**os.environ, "PYTHONPATH": ROOT}, capture_output=True, text=True)
    build(sound, tmp_path / "one")
    build(sound, tmp_path / "two", "doubled")
    look = lambda name: shell("inspect", name, "--out", "r-" + name, "--history", "h.json", "--fail-on", "new", "--no-attachments", "--no-ots", "--json-only")
    assert look("one").returncode == 0 and look("one").returncode == 0
    r = look("two")
    assert r.returncode == 1 and "1 finding new" in r.stdout
    assert len(json.loads((tmp_path / "h.json").read_text())["builds"]) == 2
    assert len(shell("history", "h.json").stdout.splitlines()) == 3
    assert shell("history", "one", "two", "--find", "H").stdout == "two: Sketch Sans Bold: redrawn\n"
    assert shell("history", "one", "two", "--find", "W").stdout == "W is the same in all 2 builds\n"
    assert shell("history", "one", "two").stdout.startswith("two: 1 of 4 styles changed; glyphs redrawn 1")
    assert shell("history", "one", "h.json").returncode == 2
