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
from test_checks import DIGITS_TF, LANGS, W, _patch, inspect, kerned, one  # noqa: E402


PLAIN = [c for c in W if c < 0x7F]  # no accents above the capitals


def box_to(top, bottom=0):
    return lambda pen: fk.box(pen, top, bottom=bottom)


def said(folder, check, **kw):
    """{action: summary} of one check on a folder."""
    return {i["action"]: i["summary"] for i in inspect(folder, only=[check], **kw)["issues"]}


def win(ascent):
    return dict(usWinAscent=ascent, usWinDescent=200)


def boxes(*sides):
    """A glyph of boxes, each (left, bottom, right, top)."""
    return lambda pen: [fk.box(pen, top, left, right, bottom) for left, bottom, right, top in sides]


def bearings(count):
    """The stored side bearing of so many glyphs is 20 units off."""
    def mutate(font):
        for name in font.getGlyphOrder()[40:40 + count]:
            font["hmtx"][name] = (font["hmtx"][name][0], font["hmtx"][name][1] + 20)
    return mutate


def values(table, **fields):
    return lambda font: [setattr(font[table], k, v) for k, v in fields.items()]


def overlapping(font):
    font["glyf"]["uni0042"].flags[0] |= 0x40


def shorter_first(font):
    for lookup in font["GSUB"].table.LookupList.Lookup:
        for sets in lookup.SubTable[0].ligatures.values():
            sets.sort(key=lambda l: len(l.Component))


LETTERS = [c for c in W if chr(c).isalpha() or chr(c).isdigit()]
FFI = dict(extra_glyphs={"f_f": (900, 700), "f_f_i": (1300, 700)}, fea=LANGS + "feature liga { sub uni0066 uni0066 uni0069 by f_f_i; sub uni0066 uni0066 by f_f; } liga;\n")


@pytest.mark.parametrize("what,check,build,expected", [
    # the em is 1000: Windows metrics 750/200, the letter drawn past them
    ("common letter, 3 % of the em", "metrics.win_clipping", dict(chars=PLAIN + [0xC5], shapes={0xC5: box_to(780)}, os2=win(750)), "fix"),
    ("common letter, 1 %", "metrics.win_clipping", dict(chars=PLAIN + [0xC5], shapes={0xC5: box_to(760)}, os2=win(750)), "confirm"),
    ("rare letter, 10 %", "metrics.win_clipping", dict(chars=PLAIN + [0x1FA], shapes={0x1FA: box_to(850)}, os2=win(750)), "confirm"),
    ("a bracket, 10 %", "metrics.win_clipping", dict(chars=PLAIN, shapes={0x28: box_to(850)}, os2=win(750)), "ok"),
    ("everything inside", "metrics.win_clipping", dict(chars=PLAIN, os2=win(750)), None),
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
    ("a word space as wide as an m", "glyphs.spaces", dict(widths={0x20: 550, 0xA0: 550}), "confirm"),
    ("a word space like a hair", "glyphs.spaces", dict(widths={0x20: 80, 0xA0: 80}), "confirm"),
    ("a narrow word space", "glyphs.spaces", dict(widths={0x20: 120, 0xA0: 120}), None),
    ("a monospaced font", "glyphs.spaces", dict(widths=dict.fromkeys(W, 600), mutate=values("post", isFixedPitch=1)), None),
    # figures without a feature
    ("a figure ten units off the nine", "glyphs.tabular", dict(widths={0x31: 590}), "confirm"),
    ("a narrow one", "glyphs.tabular", dict(widths={0x31: 400}), None),
    # the wrong letter
    ("è drawn as é", "glyphs.mixed_up", dict(shapes={0xE8: fk.letter(0xE9)}), "fix"),
    ("è without its accent", "glyphs.mixed_up", dict(shapes={0xE8: fk.letter(0x65)}), "fix"),
    ("grave = acute over two letters: a drawing", "glyphs.mixed_up", dict(shapes={0xE8: fk.letter(0xE9), 0xE0: fk.letter(0xE1)}), "ok"),
    ("a capital without its small letter", "charset.case_pairs", dict(chars=[c for c in W if c != 0xE9]), "confirm"),
    ("capitals only", "charset.case_pairs", dict(chars=[c for c in W if not chr(c).islower()]), None),
    # widths and side bearings
    ("a letter without a width", "glyphs.zero_width", dict(widths={0x42: 0}), "fix"),
    ("a rare sign without a width", "glyphs.zero_width", dict(widths={0x2021: 0}), "confirm"),
    ("three bearings off", "glyphs.bearings", dict(mutate=bearings(3)), "confirm"),
    ("forty bearings off: moved on purpose", "glyphs.bearings", dict(mutate=bearings(40)), None),
    # contours
    ("a contour inside the black", "outline.filled", dict(shapes={0x42: boxes((50, 0, 550, 700), (150, 100, 450, 600))}), "fix"),
    ("a small one at the edge", "outline.filled", dict(shapes={0x42: boxes((50, 0, 550, 700), (50, 0, 150, 100))}), None),
    ("a small one at the edge, hidden", "outline.stray", dict(shapes={0x42: boxes((50, 0, 550, 700), (50, 0, 150, 100))}), "confirm"),
    ("one contour twice", "outline.stray", dict(shapes={0x42: boxes((50, 0, 550, 700), (50, 0, 550, 700))}), "fix"),
    ("a speck", "outline.stray", dict(shapes={0x42: boxes((50, 0, 550, 700), (570, 0, 575, 5))}), "confirm"),
    ("a small dot is no speck", "outline.stray", dict(shapes={0x42: boxes((50, 0, 550, 700), (570, 0, 590, 20))}), None),
    ("two parts that cross", "outline.overlaps", dict(shapes={0x42: boxes((50, 0, 350, 700), (250, 200, 550, 500))}), "fix"),
    ("two parts that touch", "outline.overlaps", dict(shapes={0x42: boxes((50, 0, 300, 700), (300, 200, 550, 500))}), None),
    ("marked as overlapping", "outline.overlaps", dict(shapes={0x42: boxes((50, 0, 350, 700), (250, 200, 550, 500))}, mutate=overlapping), "confirm"),
    # table values
    ("one width, nobody says so", "post.fixed_pitch", dict(widths=dict.fromkeys(W, 600)), "confirm"),
    ("one width, said", "post.fixed_pitch", dict(widths=dict.fromkeys(W, 600), mutate=values("post", isFixedPitch=1)), None),
    ("nine letters in ten of one width", "post.fixed_pitch", dict(widths={c: 600 for c in LETTERS[:-len(LETTERS) // 10]}), None),
    ("the average width a third off", "os2.average_width", dict(mutate=values("OS/2", xAvgCharWidth=760)), None),
    ("Cyrillic that is not declared", "os2.unicode_ranges", dict(chars=W + list(range(0x410, 0x450)), mutate=values("OS/2", ulUnicodeRange1=3)), "confirm"),
    ("a slanted cursor in an upright font", "post.italic", dict(mutate=values("hhea", caretSlopeRise=1000, caretSlopeRun=200)), "fix"),
    # names
    ("a space at the end", "names.spaces", dict(names={"familyName": "Test Sans "}), "fix"),
    ("a no-break space", "names.spaces", dict(names={"fullName": "Test\u00a0Sans Regular"}), "fix"),
    # ligatures
    ("the longer ligature first", "layout.ligatures", FFI, None),
    ("the shorter one first", "layout.ligatures", dict(FFI, mutate=shorter_first), "fix"),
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


def test_a_promise_about_side_bearings_counts(tmp_path):
    """Bit 1 of head.flags says that hmtx and the outlines agree. fontTools clears it when they do not, so it is set in the file."""
    _patch(one(tmp_path, mutate=bearings(3)), "head", 16, b"\x00\x03")
    assert list(said(tmp_path, "glyphs.bearings")) == ["fix"]


def styles(folder, extra, order=("Light", "Regular", "Medium", "Bold"), **common):
    """Four weights, `extra` for each: the family that new rules hold a style against."""
    fk.family(folder, styles=order, web=False, per_style=dict(zip(order, extra)), **common)


def pair(*values):
    return [dict(fea=kerned(("uni0054", "uni0056", x)) if x else kerned()) for x in values]


@pytest.mark.parametrize("what,values,expected", [
    ("lost in one weight", (-90, -85, 0, -80), "fix"),
    ("lost, but nowhere strong", (-30, -30, 0, -30), "confirm"),
    ("the opposite sign", (-90, -85, 60, -80), "fix"),
    ("fades with the weight", (-90, -60, -30, 0), None),
    ("strong at one end only", (-200, -90, -80, -70), None),
    ("five times more in the middle", (-60, -60, -400, -60), "fix"),
    ("a little apart", (-60, -40, -70, -50), None),
])
def test_a_pair_is_judged_by_the_family(tmp_path, what, values, expected):
    styles(tmp_path, pair(*values))
    assert list(said(tmp_path, "layout.kern_family")) == ([expected] if expected else [])


def test_two_styles_agree_on_nothing(tmp_path):
    fk.family(tmp_path, styles=("Regular", "Bold"), web=False, per_style={"Bold": pair(0)[0]}, fea=kerned(("uni0054", "uni0056", -90)))
    result = inspect(tmp_path, only=["layout.kern_family", "layout.features_family", "tables.family_same"])
    assert not result["issues"] and not any(c["files_checked"] for c in result["checks"])  # not "passed": nobody looked


@pytest.mark.parametrize("what,alike,expected", [
    ("a letter of the Regular in the Bold", "B", "fix"),
    ("a sign of formulas", "µ", "confirm"),
    ("a third of the set", "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", "ok"),
])
def test_what_two_weights_may_share(tmp_path, what, alike, expected):
    fk.family(tmp_path, web=False, per_style={"Bold": {"shapes": {ord(c): fk.letter(ord(c)) for c in alike}}})
    assert list(said(tmp_path, "outline.other_style")) == [expected]


@pytest.mark.parametrize("what,still,expected", [("a letter", "B", "fix"), ("a sign of formulas", "µ", "confirm"), ("a third of the set: an axis for the rest", "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", None)])
def test_what_may_stand_still_along_an_axis(tmp_path, what, still, expected):
    fk.variable(tmp_path, statics=False, mutate=lambda f: [f["gvar"].variations.update({fk.gname(ord(c)): []}) for c in still])
    assert list(said(tmp_path, "vf.frozen")) == ([expected] if expected else [])


@pytest.mark.parametrize("at,expected", [(700, None), (650, None), (600, "confirm")])
def test_an_instance_called_bold_stands_at_700(tmp_path, at, expected):
    fk.variable(tmp_path, statics=False, instances=(("Regular", 400), ("Bold", at)))
    assert list(said(tmp_path, "vf.instance_names")) == ([expected] if expected else [])


def test_one_family_spelled_in_two_ways(tmp_path):
    one(tmp_path)
    one(tmp_path, "TestSans-Bold.ttf", family="TestSans", style="Bold", shapes={0x42: fk.letter(0x42)})
    assert list(said(tmp_path, "names.spaces")) == ["confirm"]
    assert list(said(tmp_path, "outline.other_style")) == ["fix"]  # still held against each other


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
