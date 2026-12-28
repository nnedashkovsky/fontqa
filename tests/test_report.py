"""The report that shows: places on the glyph, the verdict, the text for Glyphs, and the page around it.

Run: python3 -m pytest tests/test_report.py
"""

import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

import fontkit as fk  # noqa: E402
import test_checks as t  # noqa: E402
from core import figures  # noqa: E402
from core.report_html import render  # noqa: E402


def _ring_backwards(pen):
    """An o whose only contour runs the wrong way for TrueType."""
    pen.moveTo((300, 0))
    pen.qCurveTo((550, 0), (550, 250))
    pen.qCurveTo((550, 500), (300, 500))
    pen.qCurveTo((50, 500), (50, 250))
    pen.qCurveTo((50, 0), (300, 0))
    pen.closePath()


def broken_font(folder):
    """Desktop/Bad-Regular.ttf: one fault of every kind that is drawn."""
    fk.build(os.path.join(folder, "Desktop", "Bad-Regular.ttf"), family="Bad",
             shapes={0x6F: _ring_backwards, 0x4F: t._with_spike, 0x53: t._quad_bulge, 0x45: t._doubled_point},
             widths={0xA0: 350, "uni0031.tf": 560}, fea=t.LANGS + t.TNUM + t.KERN,
             extra_glyphs=dict(t.DIGITS_TF, **{"uni0041.ss01": (600, 700)}), os2={"usWinAscent": 650})


@pytest.fixture(scope="module")
def bad(tmp_path_factory):
    folder = str(tmp_path_factory.mktemp("bad"))
    broken_font(folder)
    return t.inspect(folder)


def issue(result, check):
    return next(i for i in result["issues"] if i["check"] == check)


def test_every_mark_is_on_the_glyph_it_is_about(bad):
    seen = 0
    for i in bad["issues"]:
        for fig in i["figures"]:
            if fig["kind"] != "glyph":
                continue
            assert fig["d"], (i["check"], fig["glyph"])
            x0, y0, x1, y1 = fig["box"]
            for m in fig["marks"]:
                if "at" in m:
                    seen += 1
                    assert x0 - 1 <= m["at"][0] <= x1 + 1 and y0 - 1 <= m["at"][1] <= y1 + 1, (i["check"], fig["glyph"], m)
    assert seen >= 3


def test_an_extreme_is_marked_where_the_curve_turns(bad):
    (mark,) = [m for m in issue(bad, "outline.extrema")["figures"][0]["marks"]]
    # _quad_bulge: a symmetric curve, its top is half way up to the handle
    fig = issue(bad, "outline.extrema")["figures"][0]
    assert mark["at"][1] == pytest.approx(fig["box"][3], abs=1)
    assert mark["edge"][0] == "y"


def test_a_handle_above_the_line_does_not_cut_a_letter(bad):
    cut = issue(bad, "metrics.win_clipping")
    assert not any(g.startswith("uni0053 ") for g in cut["glyphs"])  # the handle reaches 900, the curve stays under 650
    for fig in cut["figures"]:
        assert any(m.get("cut") == 1 and fig["box"][3] > m["y"] for m in fig["marks"]), fig["glyph"]


def test_rows_point_at_the_odd_width(bad):
    (fig,) = issue(bad, "glyphs.tabular")["figures"]
    assert [x["glyph"] for x in fig["items"] if x["odd"]] == ["uni0031.tf"]
    assert {x["adv"] for x in fig["items"]} == {560, 600}


def test_direction_shows_the_contour_and_its_way(bad):
    marks = issue(bad, "outline.direction")["figures"][0]["marks"]
    assert marks[0]["contour"].startswith("M") and len(marks[0]["arrow"]) == 4


def test_figures_keep_to_the_budget(tmp_path, monkeypatch):
    monkeypatch.setattr(figures, "BUDGET", 2500)
    fk.build(os.path.join(tmp_path, "Desktop", "Low-Regular.ttf"), family="Low", os2={"usWinAscent": 650})
    cut = issue(t.inspect(tmp_path), "metrics.win_clipping")
    assert 0 < sum(len(json.dumps(f, ensure_ascii=False)) for f in cut["figures"]) <= 2500
    assert cut["figures_more"] and cut["copy"]["count"] > figures.PER_ISSUE  # the names are never cut


class _View:
    ok = True

    def __init__(self, chars):
        self.chars = chars

    def char_of(self, name):
        return self.chars.get(name)


def test_text_for_glyphs():
    view = {"a.ttf": _View({"A": 0x41, "A-cy": 0x410, "slash": 0x2F, "space": 0x20, "acutecomb": 0x301, "Ohm": 0x2126})}
    names = [("a.ttf", n) for n in ("A", "A.ss01", "A-cy", "slash", "space", "acutecomb", "Ohm", "A")]
    copy = figures._copy(names, view)
    # characters as they are; a slash would start a name, a space vanish, a mark jump on the letter before it, Ohm turn into Omega
    assert copy == {"text": "A/A.ss01 А/slash /space /acutecomb /Ohm", "count": 7, "total": 7, "of": "glyph"}
    assert figures._copy([], view) is None
    # a kerning pair stands together, a space before the next one
    pairs = figures._copy([("a.ttf", ("A", "slash")), ("a.ttf", ("A-cy", "A")), ("a.ttf", ("A", "slash"))], view)
    assert pairs == {"text": "A/slash АA", "count": 2, "total": 2, "of": "pair"}


@pytest.mark.parametrize("said,shown", [
    ("copies of one style differ", "Copies of one style differ"), ("non-RIBBI style", "Non-RIBBI style"),
    ("é and è have one drawing", "é and è have one drawing"), ("и: no advance width", "и: no advance width"), ("xAvgCharWidth is 12", "xAvgCharWidth is 12"),
    ("uni0410 is empty", "uni0410 is empty"), ("zero.tf is wide", "zero.tf is wide"), ("grad: a tag", "grad: a tag"),
    ("1 glyphs have extremes", "1 glyph has extremes"), ("21 glyphs have extremes", "21 glyphs have extremes"), ("1–2 units off", "1–2 units off"),
    ("name ID 1 has 31 characters", "Name ID 1 has 31 characters"), ("1 non-default instances use name ID 2 or 17", "1 non-default instance uses name ID 2 or 17"),
    ("1 Western European characters missing", "1 Western European character missing"),
])
def test_a_summary_is_a_sentence_and_a_letter_stays_itself(said, shown):
    from core.inspection import _sentence
    assert _sentence(said) == shown


def test_verdict_says_what_it_rests_on(bad, tmp_path):
    v = bad["summary"]["verdict"]
    assert v["state"] == "fix" and v["title"] == f"Not ready: {v['fix']} things to fix" and v["limits"] == []
    fk.build(os.path.join(tmp_path, "Desktop", "Good-Regular.ttf"), family="Good")
    part = t.inspect(tmp_path, only=["outline.direction"])["summary"]["verdict"]
    assert part["state"] == "clean" and "Only 1 of" in part["limits"][0]
    short = t.inspect(tmp_path, level="designer")["summary"]["verdict"]
    assert any("Drawing checks only" in x for x in short["limits"])


def test_report_puts_the_verdict_and_the_findings_first(bad):
    html = render(bad)
    order = [html.index(x) for x in (bad["summary"]["verdict"]["title"] + "<", 'class="issue', 'id="scope"')]
    assert order == sorted(order)
    assert html.count('<details class="issue') == len(bad["issues"])
    assert "Copy for Glyphs" in html and "<svg" in html
    assert "http" not in re.sub(r'(href|xmlns)="[^"]*"', "", html[html.index("<script"):])  # opens without the network


def test_report_shows_the_values_it_questions(tmp_path):
    fk.build(os.path.join(tmp_path, "Desktop", "W-Bold.ttf"), family="W", style="Bold", os2={"usWeightClass": 400})
    html = render(t.inspect(tmp_path, only=["os2.weight_class"]))
    assert re.search(r"<td class='asked'>400", html)


def test_workbook_has_the_places(bad, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from core import report_xlsx
    path = os.path.join(tmp_path, "r.xlsx")
    with open(path, "wb") as f:
        data = report_xlsx.render(bad)
        f.write(data)
    text = " ".join(str(c.value) for ws in openpyxl.load_workbook(path) for r in ws.iter_rows() for c in r if c.value)
    assert "Places on the glyphs" in text


def test_page_modules_import_what_exists_and_all_carry_one_version(tmp_path):
    import build_site
    build_site.main(str(tmp_path))
    app = os.path.join(tmp_path, "web", "app")
    text = {n: open(os.path.join(app, n), encoding="utf-8").read() for n in os.listdir(app)}
    page = open(os.path.join(tmp_path, "web", "index.html"), encoding="utf-8").read()
    versions = set(re.findall(r"\?v=(\w+)", page + "".join(text.values())))
    assert len(versions) == 1
    assert re.search(r'src="app/main\.js\?v=', page) and re.search(r'href="page\.css\?v=', page)
    for name, body in text.items():
        for names, module in re.findall(r'import \{ ([^}]+) \} from "\./([\w-]+\.js)', body):
            for x in names.split(", "):
                assert re.search(rf"export (async function|function|const|let) {re.escape(x)}(?!\w)", text[module]), (name, x, module)
        assert not re.search(r'from "\./[\w-]+\.js"', body), name  # every address is stamped
    ids = set(re.findall(r'id="([\w-]+)"', page)) | set(re.findall(r'(?:id=|newFrame\()"([\w-]+)"', "".join(text.values())))
    for name, body in text.items():
        for x in re.findall(r'\$\("#([\w-]+)"\)', body):
            assert x in ids, (name, x)
