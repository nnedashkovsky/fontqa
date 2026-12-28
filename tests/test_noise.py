"""Where a rule changes its mind: a case just past the threshold and one just before it, and what each rule may call a Fix.

test_checks.py proves that every rule fires. This file holds the other half: that it does not shout.
"""

import os
import random
import sys
import unicodedata

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fontkit as fk  # noqa: E402
from core import tracks  # noqa: E402
from core.checks import load_all  # noqa: E402
from test_checks import DIGITS_TF, LANGS, W, _patch, anchored, inspect, kerned, one  # noqa: E402


PLAIN = [c for c in W if c < 0x7F]  # no accents above the capitals
CYR = list(range(0x410, 0x450))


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
    ("two ems of nothing after an accent", "glyphs.zero_width", dict(widths={0xB4: 2550}), None),
    ("a unit more", "glyphs.zero_width", dict(widths={0xB4: 2551}), "fix"),
    ("a dash as long as its width", "glyphs.zero_width", dict(widths={0x2014: 4000}, shapes={0x2014: boxes((50, 200, 3950, 280))}), None),
    ("wide signs by the dozen: meant so", "glyphs.zero_width", dict(widths=dict.fromkeys(W[40:80], 3000)), None),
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


# ------------------------------------------------------------------ one is not like the others

WEIGHTS = ("Light", "Regular", "Medium", "Bold")
SIGNS = sorted({*W, *map(ord, "−≠≤≥≈")})  # with the twelve signs of arithmetic of the kit


def edged(ch, left=0, foot=0, right=0, top=0, weight=400, lean=0):
    """A character of the kit with its edges moved."""
    cp, grow = ord(ch), round((weight - 400) / 15)
    return lambda pen: fk.box(pen, fk.height(cp) + top, 50 - grow + left, fk.advance_of(cp) - 50 + grow + right, foot, lean)


def accented(ch, dx=0, dy=0, weight=400, parts=1):
    """An accented letter of the kit with its accent moved, or in two parts."""
    def draw(pen):
        fk.letter(ord(unicodedata.normalize("NFD", ch)[0]), weight)(pen)
        for left, bottom, right, top in fk.accents(ord(ch)):
            for n in range(parts):
                fk.box(pen, top + dy + 100 * n, left + dx, right + dx, bottom + dy + 100 * n)
    return draw


def in_some(folder, count, change, **common):
    """Four weights, `change(weight class)` for the last but one and so many before it: a slip in one, a decision in two."""
    odd = WEIGHTS[3 - count:3]
    styles(folder, [change(fk.WEIGHTS[s]) if s in odd else {} for s in WEIGHTS], order=WEIGHTS, **common)


@pytest.mark.parametrize("what,build,expected", [
    # one font alone: the accents of the others say where one belongs
    ("the acute of é 40 aside", dict(shapes={0xE9: accented("é", dx=40)}), None),
    ("41 aside", dict(shapes={0xE9: accented("é", dx=41)}), "fix"),
    ("41 too high", dict(shapes={0xE9: accented("é", dy=41)}), "fix"),
    ("š of two parts, the other carons of one", dict(shapes={0x161: accented("š", parts=2)}), "fix"),
    ("å of two parts: only two letters have a ring", dict(shapes={0xE5: accented("å", parts=2)}), None),
    ("half of the carons of two parts", dict(shapes={c: accented(chr(c), parts=2) for c in (0x161, 0x160)}), None),
])
def test_accents_of_one_font(tmp_path, what, build, expected):
    one(tmp_path, **build)
    assert list(said(tmp_path, "glyphs.accents")) == ([expected] if expected else [])


@pytest.mark.parametrize("dx,dy,expected", [(60, 0, "fix"), (0, 60, None)])
def test_a_cyrillic_breve_may_be_another_one(tmp_path, dx, dy, expected):
    chars = sorted({*W, *map(ord, "иѝйӥӣăĕŏŭğāēōū")})
    one(tmp_path, chars=chars, shapes={0x439: accented("й", dx, dy)})
    assert list(said(tmp_path, "glyphs.accents")) == ([expected] if expected else [])


@pytest.mark.parametrize("what,count,change,expected", [
    ("25 aside in one weight", 1, lambda w: dict(shapes={0xE9: accented("é", dx=25, weight=w)}), None),
    ("26 aside", 1, lambda w: dict(shapes={0xE9: accented("é", dx=26, weight=w)}), "confirm"),
    ("41 aside", 1, lambda w: dict(shapes={0xE9: accented("é", dx=41, weight=w)}), "fix"),
    ("41 aside in two weights of four", 2, lambda w: dict(shapes={0xE9: accented("é", dx=41, weight=w)}), None),
    ("a dot too many in one", 1, lambda w: dict(shapes={0xEB: accented("ë", parts=2, weight=w)}), "fix"),
    ("in two: a drawing", 2, lambda w: dict(shapes={0xEB: accented("ë", parts=2, weight=w)}), None),
])
def test_accents_of_a_family(tmp_path, what, count, change, expected):
    in_some(tmp_path, count, change)
    assert list(said(tmp_path, "glyphs.accents")) == ([expected] if expected else [])


def pieces(n, top=0, foot=0):
    """A capital of the kit cut into so many bars, with its foot and its top moved."""
    step = (fk.CAP + top - foot) // n
    return boxes(*((50, foot + step * k, 550, fk.CAP + top if k == n - 1 else foot + step * (k + 1) - 20) for k in range(n)))


@pytest.mark.parametrize("what,count,shape,expected", [
    ("two parts, 45 lower", 1, lambda w: pieces(2, top=-45), None),
    ("two parts, 46 lower", 1, lambda w: pieces(2, top=-46), "confirm"),
    ("the foot 46 higher", 1, lambda w: pieces(2, foot=46), "confirm"),
    ("two parts, 150 lower: no weight does that", 1, lambda w: pieces(2, top=-150), "fix"),
    ("two parts of the same height: a bar cut through", 1, lambda w: pieces(2), None),
    ("300 lower in one part", 1, lambda w: pieces(1, top=-300), None),
    ("in two weights of four", 2, lambda w: pieces(2, top=-300), None),
    ("the drawing of é", 1, lambda w: fk.letter(0xE9, w), "fix"),
])
def test_another_sign_in_one_style(tmp_path, what, count, shape, expected):
    in_some(tmp_path, count, lambda w: dict(shapes={0xB0: shape(w)}))
    assert list(said(tmp_path, "glyphs.same_sign")) == ([expected] if expected else [])


@pytest.mark.parametrize("what,shape,expected", [("another drawing", pieces(2, top=-300), None), ("the drawing of é", fk.letter(0xE9, 400), "fix")])
def test_two_witnesses_need_the_name_of_the_sign(tmp_path, what, shape, expected):
    styles(tmp_path, [{}, dict(shapes={0xB0: shape}), {}], order=("Light", "Regular", "Bold"))
    assert list(said(tmp_path, "glyphs.same_sign")) == ([expected] if expected else [])


def test_a_pattern_may_have_more_dots(tmp_path):
    many = {s: pieces(13 + (s == "Medium"), top=-300 * (s == "Medium")) for s in WEIGHTS}
    fk.family(tmp_path, styles=WEIGHTS, web=False, per_style={s: dict(shapes={0xB0: d}) for s, d in many.items()})
    assert not said(tmp_path, "glyphs.same_sign")


@pytest.mark.parametrize("what,style,build,expected", [
    ("a unit lower", "Regular", dict(shapes={0x29: edged(")", foot=-1, top=-1)}), None),
    ("two units lower", "Regular", dict(shapes={0x29: edged(")", foot=-2, top=-2)}), "confirm"),
    ("five units lower", "Regular", dict(shapes={0x29: edged(")", foot=-5, top=-5)}), "fix"),
    ("shorter at the top", "Regular", dict(shapes={0xBB: edged("»", top=-6)}), "fix"),
    ("three units wider", "Regular", dict(shapes={0x29: edged(")", right=3)}), None),
    ("four units wider", "Regular", dict(shapes={0x29: edged(")", right=4)}), "confirm"),
    ("eight wider in an italic", "Italic", dict(shapes={0x29: edged(")", right=8, lean=30)}, mutate=values("post", italicAngle=-3)), None),
    ("nine wider in an italic", "Italic", dict(shapes={0x29: edged(")", right=9, lean=30)}, mutate=values("post", italicAngle=-3)), "confirm"),
    ("quotes that are turned, not mirrored", "Regular", dict(shapes={0x201D: edged("”", foot=-30, top=-30)}), None),
])
def test_the_second_sign_of_a_pair(tmp_path, what, style, build, expected):
    one(tmp_path, f"TestSans-{style}.ttf", style=style, **build)
    assert list(said(tmp_path, "glyphs.brackets")) == ([expected] if expected else [])


@pytest.mark.parametrize("what,widths,expected", [
    ("a unit wider", {0xD7: 601}, None),
    ("two units wider", {0xD7: 602}, "confirm"),
    ("three signs of twelve", dict.fromkeys(map(ord, "×÷≈"), 640), "confirm"),
    ("four of twelve: no common width", dict.fromkeys(map(ord, "×÷≈¬"), 640), None),
])
def test_the_width_of_the_signs(tmp_path, what, widths, expected):
    one(tmp_path, chars=[c for c in SIGNS if c != 0xB1], widths=widths)
    assert list(said(tmp_path, "glyphs.sign_widths")) == ([expected] if expected else [])


def test_four_signs_have_no_common_width(tmp_path):
    one(tmp_path, chars=[c for c in W if chr(c) not in "±×÷¬"], widths={0x3D: 640})  # + = < >
    result = inspect(tmp_path, only=["glyphs.sign_widths"])
    assert not result["issues"] and not any(c["files_checked"] for c in result["checks"])


@pytest.mark.parametrize("count,expected", [(1, "fix"), (2, None)])
def test_a_sign_with_its_own_width_in_a_family(tmp_path, count, expected):
    in_some(tmp_path, count, lambda w: dict(widths={0xD7: 612}), chars=SIGNS)
    assert list(said(tmp_path, "glyphs.sign_widths")) == ([expected] if expected else [])


@pytest.mark.parametrize("what,shapes,expected", [
    ("four units", {0x6E: edged("n", foot=4)}, None),
    ("five units", {0x6E: edged("n", foot=5)}, "confirm"),
    ("two letters", {ord(c): edged(c, foot=8) for c in "nm"}, "confirm"),
    ("three letters: a habit", {ord(c): edged(c, foot=8) for c in "nmr"}, None),
    ("41 units: another form", {0x6E: edged("n", foot=41)}, None),
])
def test_the_line_of_one_font(tmp_path, what, shapes, expected):
    one(tmp_path, shapes=shapes)
    assert list(said(tmp_path, "outline.zones")) == ([expected] if expected else [])


@pytest.mark.parametrize("what,count,units,expected", [
    ("two units in one weight", 1, 2, None), ("three", 1, 3, "confirm"), ("five", 1, 5, "fix"), ("eight in two weights", 2, 8, None),
])
def test_the_line_of_a_family(tmp_path, what, count, units, expected):
    in_some(tmp_path, count, lambda w: dict(shapes={0x6E: edged("n", foot=units, weight=w)}))
    assert list(said(tmp_path, "outline.zones")) == ([expected] if expected else [])


def level(rise):
    """A long bar whose upper edge climbs by so much."""
    def draw(pen):
        pen.moveTo((50, 200))
        pen.lineTo((50, 280))
        pen.lineTo((450, 280 + rise))
        pen.lineTo((450, 200))
        pen.closePath()
    return draw


@pytest.mark.parametrize("what,style,shapes,expected", [
    ("a stem three units off", "Regular", {0x48: edged("H", lean=3)}, "confirm"),
    ("four units: it leans", "Regular", {0x48: edged("H", lean=4)}, None),
    ("a short stem", "Regular", {0x48: edged("H", top=-560, lean=2)}, None),
    ("a bar two units off", "Regular", {0x2D: level(2)}, "confirm"),
    ("a bar in an italic", "Italic", {0x2D: level(2)}, "confirm"),
    ("a stem in an italic", "Italic", {0x48: edged("H", lean=2)}, None),
    ("a tenth of the font", "Regular", {ord(c): edged(c, lean=2) for c in "ABCDEFGHIJKLMNOPQRSTUVW"}, None),
])
def test_what_misses_the_straight(tmp_path, what, style, shapes, expected):
    one(tmp_path, f"TestSans-{style}.ttf", style=style, shapes=shapes, mutate=values("post", italicAngle=-3) if style == "Italic" else None)
    assert list(said(tmp_path, "outline.near_straight")) == ([expected] if expected else [])


@pytest.mark.parametrize("what,build,expected", [
    # the same outline
    ("А a unit wider than A", dict(widths={0x410: 601}), None),
    ("two units", dict(widths={0x410: 602}), "confirm"),
    ("ten units", dict(widths={0x410: 610}), "fix"),
    ("six of eighteen: two alphabets", dict(widths=dict.fromkeys(map(ord, "АВЕКМН"), 610)), None),
    # a slightly different one
    ("an edge 25 aside", dict(shapes={0x410: edged("А", right=25)}), "fix"),
    ("an edge 26 aside: another letterform", dict(shapes={0x410: edged("А", right=26)}), None),
    ("К has arms of its own", dict(shapes={0x41A: edged("К", right=20)}), None),
    ("seven pairs say nothing", dict(chars=W + [ord(c) for c in "АВЕКМНО"], widths={0x410: 620}), None),
])
def test_letters_of_two_scripts(tmp_path, what, build, expected):
    one(tmp_path, **{"chars": W + CYR, **build})
    assert list(said(tmp_path, "glyphs.script_twins")) == ([expected] if expected else [])


@pytest.mark.parametrize("what,count,change,expected", [
    ("drawn differently in one weight", 1, lambda w: dict(shapes={0x410: edged("А", right=20, weight=w)}), "fix"),
    ("in two of four", 2, lambda w: dict(shapes={0x410: edged("А", right=20, weight=w)}), None),
    ("the same outline is never meant to stand apart", 2, lambda w: dict(widths={0x410: 620}), "fix"),
])
def test_letters_of_two_scripts_in_a_family(tmp_path, what, count, change, expected):
    in_some(tmp_path, count, change, chars=W + CYR)
    assert list(said(tmp_path, "glyphs.script_twins")) == ([expected] if expected else [])


ACUTE = dict(chars=W + [0x301], widths={0x301: 0}, shapes={0x301: boxes((228, fk.XH + 20, 272, fk.XH + 80))})  # as in the ready letters


@pytest.mark.parametrize("what,at,expected", [
    ("15 from its place in é", (265, fk.XH), None), ("16", (266, fk.XH), "confirm"), ("40", (250, fk.XH + 40), "fix"),
])
def test_an_anchor_against_the_ready_letter(tmp_path, what, at, expected):
    one(tmp_path, fea=anchored(e=at), **ACUTE)
    assert list(said(tmp_path, "layout.anchors")) == ([expected] if expected else [])


def test_anchors_that_all_disagree_with_the_ready_letters(tmp_path):
    """Four letters of nine: the ready letters are drawn by another rule, nobody knows which one is right."""
    one(tmp_path, fea=anchored(**{c: (300, fk.XH) for c in "aeou"}), **ACUTE)
    assert not said(tmp_path, "layout.anchors")


@pytest.mark.parametrize("what,count,at,expected", [
    ("25 aside in one weight", 1, (275, fk.XH), None), ("26", 1, (276, fk.XH), "confirm"), ("40", 1, (250, fk.XH + 40), "fix"), ("60 in two weights", 2, (310, fk.XH), None),
])
def test_an_anchor_against_the_family(tmp_path, what, count, at, expected):
    # a mark as wide as the letter: nothing to compare with in the ready letters
    in_some(tmp_path, count, lambda w: dict(fea=anchored(e=at)), chars=W + [0x301], widths={0x301: 0}, fea=anchored())
    assert list(said(tmp_path, "layout.anchors")) == ([expected] if expected else [])


def test_anchors_that_all_move_with_the_weight(tmp_path):
    up = lambda n: dict(fea=anchored(**{c: (250, fk.XH + n) for c in "aeiou"}, **{c: (300, fk.CAP + n) for c in "AEIOU"}))
    styles(tmp_path, [up(0), up(0), up(0), up(60)], order=WEIGHTS, chars=W + [0x301], widths={0x301: 0})
    assert not said(tmp_path, "layout.anchors")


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
