"""Where a rule changes its mind: a case just past the threshold and one just before it, and what each rule may call a Fix.

test_checks.py proves that every rule fires. This file holds the other half: that it does not shout.
"""

import os
import random
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fontkit as fk  # noqa: E402
from core import tracks  # noqa: E402
from core.checks import load_all  # noqa: E402
from test_checks import DIGITS_TF, LANGS, W, inspect, one  # noqa: E402


def box_to(top, bottom=0):
    return lambda pen: fk.box(pen, top, bottom=bottom)


def said(folder, check, **kw):
    """{action: summary} of one check on a folder."""
    return {i["action"]: i["summary"] for i in inspect(folder, only=[check], **kw)["issues"]}


def win(ascent):
    return dict(usWinAscent=ascent, usWinDescent=200)


@pytest.mark.parametrize("what,check,build,expected", [
    # the em is 1000: Windows metrics 750/200, the letter drawn past them
    ("common letter, 3 % of the em", "metrics.win_clipping", dict(shapes={0xC5: box_to(780)}, os2=win(750)), "fix"),
    ("common letter, 1 %", "metrics.win_clipping", dict(shapes={0xC5: box_to(760)}, os2=win(750)), "confirm"),
    ("rare letter, 10 %", "metrics.win_clipping", dict(chars=W + [0x1FA], shapes={0x1FA: box_to(850)}, os2=win(750)), "confirm"),
    ("a bracket, 10 %", "metrics.win_clipping", dict(shapes={0x28: box_to(850)}, os2=win(750)), "ok"),
    ("everything inside", "metrics.win_clipping", dict(os2=win(750)), None),
    # combining marks
    ("acute, 20 units", "glyphs.mark_widths", dict(chars=W + [0x301], widths={0x301: 20}), "fix"),
    ("acute, 2 units", "glyphs.mark_widths", dict(chars=W + [0x301], widths={0x301: 2}), "confirm"),
    ("a mark no living language types", "glyphs.mark_widths", dict(chars=W + [0x346], widths={0x346: 200}), "confirm"),
    ("one mark without a feature", "layout.marks", dict(chars=W + [0x326], widths={0x326: 0}), "ok"),
    ("five marks without a feature", "layout.marks", dict(chars=W + list(range(0x300, 0x305)), widths={c: 0 for c in range(0x300, 0x305)}), "confirm"),
    # weight class of a Bold (700) and an ExtraLight (200)
    ("Bold at 400", "os2.weight_class", dict(style="Bold", os2={"usWeightClass": 400}), "fix"),
    ("Bold at 650", "os2.weight_class", dict(style="Bold", os2={"usWeightClass": 650}), "confirm"),
    ("ExtraLight at 250, the GDI remedy", "os2.weight_class", dict(style="ExtraLight", os2={"usWeightClass": 250}), None),
    # drawn alternates
    ("two small capitals, no feature", "layout.unreachable", dict(extra_glyphs={"a.sc": (600, 500), "b.sc": (600, 500)}), "fix"),
    ("one stray .case", "layout.unreachable", dict(extra_glyphs={"question.case": (600, 700)}), "confirm"),
    (".alt promises no feature", "layout.unreachable", dict(extra_glyphs={"a.alt": (600, 500), "b.alt": (600, 500)}), "confirm"),
    ("a leftover without a suffix", "layout.unreachable", dict(extra_glyphs={"mu1": (600, 500), "f_f.old": (600, 700)}), "ok"),
    # who is asked for Western European
    ("a euro is missing", "charset.store_minimum", dict(chars=sorted(set(W) - {0x20AC})), "confirm"),
    ("digits only", "charset.store_minimum", dict(chars=[0x20] + list(range(0x30, 0x3A))), None),
    ("a Chinese font", "charset.store_minimum", dict(chars=list(range(0x20, 0x7F)) + list(range(0x4E00, 0x5000))), None),
    # the spaces
    ("zero-width space with a width", "glyphs.spaces", dict(chars=W + [0x200B], widths={0x200B: 200}), "ok"),
    ("no-break space of another width", "glyphs.spaces", dict(widths={0xA0: 400}), "fix"),
    ("a font without glyph names", "glyphs.notdef", dict(post_names=False), None),
    ("an empty .notdef", "glyphs.notdef", dict(shapes={".notdef": lambda pen: None}), "confirm"),
])
def test_threshold(tmp_path, what, check, build, expected):
    style = build.get("style", "Regular")
    one(tmp_path, f"TestSans-{style}.ttf", **build)
    assert list(said(tmp_path, check)) == ([expected] if expected else [])


def bulge(units):
    """A curve whose top lies `units` above its end nodes, with no node there (a quadratic reaches half its control point)."""
    def draw(pen):
        pen.moveTo((50, 0))
        pen.lineTo((50, 600))
        pen.qCurveTo((300, 600 + 2 * units), (550, 600))
        pen.lineTo((550, 0))
        pen.closePath()
    return draw


@pytest.mark.parametrize("units,severity", [(1.5, None), (4, "low"), (12, "medium")])
def test_extremes_follow_the_em(tmp_path, units, severity):
    one(tmp_path, shapes={0x4F: bulge(units)})
    assert [i["severity"] for i in inspect(tmp_path, only=["outline.extrema"])["issues"]] == ([severity] if severity else [])


def test_a_font_drawn_without_extremes_is_a_drawing(tmp_path):
    one(tmp_path, shapes={c: bulge(12) for c in W if c > 0x20 and c not in (0xA0, 0xAD)})
    assert list(said(tmp_path, "outline.extrema")) == ["ok"]


def family(folder, **bold):
    for style, extra in (("Regular", {}), ("Italic", {}), ("Bold", bold)):
        fk.build(os.path.join(folder, f"TestSans-{style}.ttf"), style=style, **extra)


@pytest.mark.parametrize("what,os2,expected", [
    # USE_TYPO_METRICS is on: Windows reads the typo metrics, macOS hhea
    ("typo ascender moves the Windows line", {"sTypoAscender": fk.ASC + 60}, "fix"),
    ("win metrics nobody reads", {"usWinAscent": fk.ASC + 60}, "ok"),
    ("two units", {"sTypoAscender": fk.ASC + 2}, "ok"),
    ("the same", {}, None),
])
def test_a_family_is_judged_by_its_line(tmp_path, what, os2, expected):
    family(tmp_path, os2=os2)
    assert list(said(tmp_path, "metrics.family_vertical")) == ([expected] if expected else [])


def test_a_loose_font_is_not_a_delivery(tmp_path):
    loose, delivered = tmp_path / "loose", tmp_path / "delivered"
    fk.build(os.path.join(loose, "my draft.ttf"))
    fk.build(os.path.join(delivered, "Desktop", "my draft.ttf"))
    found = lambda folder: {i["check"] for i in inspect(folder)["issues"]} & {"release.formats", "release.file_names"}
    assert not found(loose) and found(delivered) == {"release.formats", "release.file_names"}
    skipped = inspect(loose)["summary"]
    assert "Formats for desktop and web" in skipped["not_applicable"]  # not "passed": nobody looked


CYR = list(range(0x410, 0x450))
ALL_SCRIPTS = LANGS + "feature kern { pos uni0041 uni0056 -50; } kern;\n"
LATIN_ONLY = "languagesystem latn dflt;\nfeature kern { pos uni0041 uni0056 -50; } kern;\n"


@pytest.mark.parametrize("fea,expected", [(ALL_SCRIPTS, "ok"), (LATIN_ONLY, "confirm")])
def test_scripts_matter_when_a_feature_is_lost(tmp_path, fea, expected):
    one(tmp_path, chars=W + CYR, fea=fea)
    assert list(said(tmp_path, "layout.scripts")) == [expected]


def test_nearly_complete_names_what_is_missing(tmp_path):
    from core import charsets as cs
    big5 = cs.sets()["Traditional Chinese: Big5 (cp950)"]
    from core.checks.charset import nearly_complete

    class View:  # 13 000 glyphs are not needed to count characters
        facts = {"glyphs": {"scripts": {"Hani": 13000}}}
        fmt = "TTF"

        def __init__(self, cmap):
            self.cmap = dict.fromkeys(cmap, "g")
    [hit] = nearly_complete(View(big5 - {0x2027, 0x2593}))
    assert hit.severity == "medium" and "Big5 (cp950) 2" in hit.summary and any(g.startswith("U+2593") for g in hit.glyphs)
    assert not list(nearly_complete(View(sorted(big5)[:12000])))


# ------------------------------------------------------------------ tracks

def test_every_check_has_a_track_and_the_report_keeps_the_order(tmp_path):
    for c in load_all():
        assert tracks.of(c.id)[0] in tracks.TRACKS
    with pytest.raises(KeyError):
        tracks.of("something.new")
    one(tmp_path, widths={0xA0: 400}, names={"licenseDescription": None}, os2={"usWinAscent": 600})
    result = inspect(tmp_path)
    order = [tracks.ORDER[i["track"]] for i in result["issues"]]
    assert order == sorted(order) and {0, 2} <= set(order)
    by = result["summary"]["by_track"]
    assert sum(t[a] for t in by.values() for a in ("fix", "confirm", "ok")) == len(result["issues"])
    from core.report_html import render
    page = render(result)
    assert "id='track-text' open" in page and "id='track-release'>" in page  # release details are there, folded


def test_release_details_never_ask_for_a_fix():
    """What the text does not depend on may ask, not demand."""
    assert not [c.id for c in load_all() if tracks.of(c.id)[0] == "release" and c.action == "fix" and c.id not in ("names.full_name", "release.font_json")]


# ------------------------------------------------------------------ damage

@pytest.mark.parametrize("seed", range(12))
def test_random_damage_never_breaks_the_run(tmp_path, seed):
    """Bytes overwritten at random places: the run ends, and a font that no longer opens is named."""
    rnd = random.Random(seed)
    path = one(tmp_path, extra_glyphs=DIGITS_TF, cff=bool(seed % 2), name="TestSans-Regular.otf" if seed % 2 else "TestSans-Regular.ttf")
    raw = bytearray(open(path, "rb").read())
    for _ in range(rnd.choice([1, 8, 60])):
        raw[rnd.randrange(len(raw))] = rnd.randrange(256)
    open(path, "wb").write(raw)
    for level in ("designer", "engineer"):
        result = inspect(tmp_path, level=level)
        if result["inventory"]["errors"]:
            assert any(i["check"] == "file.readable" for i in result["issues"])
