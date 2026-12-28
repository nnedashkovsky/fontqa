"""One is not like the others: the table of glyphs and styles (core/odd.py) and the drawings that stand side by side (bench.beside)."""

import os

import pytest

import fontkit as fk
import ufokit
from core import bench, inventory
from fontTools.ttLib.scaleUpem import scale_upem
from test_checks import CYRILLIC, TV, W, anchored, inspect, kerned
from test_noise import WEIGHTS, accented, edged, in_some, values

ACUTE = {0xE9: accented("é", dx=60)}


def table(folder, only=None, **kw):
    found = inspect(folder, only=only, **kw)["odd"]
    assert len(found) == 1
    return found[0]


def rows(t):
    """[(finding, what is drawn, [(style, text)])]"""
    called = lambda of: "".join(chr(g) if isinstance(g, int) else f"/{g}" for g in of)
    return [(g["key"].split("|")[0], called(r["of"]), [(o["style"], o["text"]) for o in r["odd"]]) for g in t["groups"] for r in g["rows"]]


def test_a_slip_in_one_style_is_a_row(tmp_path):
    in_some(tmp_path, 1, lambda w: dict(shapes={0xE9: accented("é", dx=60, weight=w)}))
    t = table(tmp_path, only=["glyphs.accents"])
    assert t["family"] == "Test Sans" and [s["name"] for s in t["styles"]] == list(WEIGHTS)
    assert rows(t) == [("glyphs.accents", "é", [("Medium", "60 to the right of its place in the other styles")])] and not t["whole"]
    [odd] = t["groups"][0]["rows"][0]["odd"]
    assert odd["file"].endswith("Desktop/TestSans-Medium.ttf") and odd["file"] in t["styles"][2]["files"]


@pytest.mark.parametrize("count,found", [(1, 1), (2, 0)])
def test_what_half_of_the_styles_have_is_no_slip(tmp_path, count, found):
    """The check of overlaps speaks for every font alone; the table leaves out what the family has in common."""
    cross = lambda pen: (fk.box(pen, 700, 50, 350), fk.box(pen, 400, 300, 550, 100))
    in_some(tmp_path, count, lambda w: dict(shapes={0x54: cross}))
    assert len(inspect(tmp_path, only=["outline.overlaps"])["issues"]) == 1
    assert len(rows(table(tmp_path, only=["outline.overlaps"]))) == found


def test_two_styles_of_eight_may_be_the_odd_ones(tmp_path):
    names = [f"{w}{s}" for s in ("", " Italic") for w in WEIGHTS]
    slip = {"shapes": {0x54: lambda pen: (fk.box(pen, 700, 50, 350), fk.box(pen, 400, 300, 550, 100))}}
    extra = {n: {"mutate": values("post", italicAngle=-3)} if "Italic" in n else {} for n in names}
    fk.family(tmp_path, styles=names, web=False, per_style={n: {**x, **(slip if n in ("Light", "Bold Italic") else {})} for n, x in extra.items()})
    t = table(tmp_path, only=["outline.overlaps"])
    assert [s["name"] for s in t["styles"]] == names  # upright before italic, light before heavy
    assert [style for style, _ in rows(t)[0][2]] == ["Light", "Bold Italic"]


def test_two_styles_have_no_table(tmp_path):
    fk.family(tmp_path, per_style={"Bold": {"shapes": ACUTE}})
    assert inspect(tmp_path, only=["glyphs."])["odd"] == []


def test_a_character_that_is_not_there(tmp_path):
    in_some(tmp_path, 1, lambda w: dict(chars=[c for c in W if c != 0x20AC]))
    t = table(tmp_path)
    assert ("charset.family_same", "€", [("Medium", "not in this style")]) in rows(t)
    assert sum(of == "€" for _, of, _ in rows(t)) == 1  # the store minimum says the same of the same character: once is enough


def test_a_character_only_one_style_has_is_not_missing_in_the_others(tmp_path):
    """The styles lack different sets, so the finding comes in two; both are asked how many styles lack a character."""
    lacks = lambda *gone: {"chars": [c for c in W if c not in gone]}
    fk.family(tmp_path, styles=WEIGHTS, web=False, per_style={"Light": lacks(0x20AC, 0xA5), "Medium": lacks(0x20AC), "Bold": lacks(0x20AC)})
    assert len(inspect(tmp_path, only=["charset.family_same"])["issues"]) == 2
    assert rows(table(tmp_path, only=["charset.family_same"])) == [("charset.family_same", "¥", [("Light", "not in this style")])]


def test_a_crowd_counts_among_those_that_lack_it(tmp_path):
    small = {"chars": W[:100]}  # half of the set is a matter of the whole style, and it lacks the euro too
    fk.family(tmp_path, styles=WEIGHTS, web=False, per_style={"Light": {"chars": [c for c in W if c not in (W[-1], W[50])]}, "Medium": small, "Bold": small})
    t = table(tmp_path, only=["charset.family_same"])
    assert [of for _, of, _ in rows(t)] == [chr(W[50])]


def test_the_letter_that_has_lost_its_other_case_is_there(tmp_path):
    in_some(tmp_path, 1, lambda w: dict(chars=[c for c in W if c != 0xC9]))
    assert ("charset.case_pairs", "é", [("Medium", "no U+00C9 É")]) in rows(table(tmp_path, only=["charset.case_pairs"]))


def test_a_pair_is_set_with_its_kerning(tmp_path):
    fk.family(tmp_path, styles=WEIGHTS, web=False, fea=kerned(TV), per_style={"Medium": {"fea": kerned()}})
    t = table(tmp_path, only=["layout.kern_family"])
    assert rows(t) == [("layout.kern_family", "TV", [("Medium", "0 (Light -90, Regular -90, Bold -90)")])]
    assert t["groups"][0]["rows"][0]["how"] == "kern"


def test_a_mark_is_set_by_the_anchors(tmp_path):
    fk.family(tmp_path, styles=WEIGHTS, web=False, chars=W + [0x301], widths={0x301: 0}, fea=anchored(), per_style={"Medium": {"fea": anchored(e=(250, 650))}})
    [row] = table(tmp_path, only=["layout.anchors"])["groups"][0]["rows"]
    assert row["of"] == [ord("e"), 0x301] and row["how"] == "set" and "150 above" in row["odd"][0]["text"]


def test_what_concerns_a_style_altogether_is_a_line_of_its_own(tmp_path):
    fk.family(tmp_path, styles=WEIGHTS, web=False, per_style={"Bold": {"names": {"version": "Version 2.000"}}})
    t = table(tmp_path, only=["names.family_consistent"])
    assert not t["groups"] and [(w["style"], w["key"].split("|")[0]) for w in t["whole"]] == [("Bold", "names.family_consistent")]


def test_a_crowd_is_a_matter_of_the_whole_style(tmp_path):
    in_some(tmp_path, 1, lambda w: dict(shapes={c: edged(chr(c), lean=2, weight=w) for c in W[33:75]}, chars=[*W, *range(0x400, 0x600)]))
    t = table(tmp_path, only=["outline.near_straight"])
    assert not t["groups"] and [w["style"] for w in t["whole"]] == ["Medium"]


def test_the_export_with_the_slip_is_the_one_that_is_named(tmp_path):
    """A style in two formats is one column; the finding may be about one of them."""
    fk.family(tmp_path, styles=WEIGHTS, web=False)
    odd = lambda w: {"shapes": {0xE9: accented("é", dx=60, weight=w)}}
    fk.family(tmp_path, styles=WEIGHTS, web=False, line="Office", ext=".otf", per_style={"Medium": odd(500)})
    t = table(tmp_path, only=["glyphs.accents"])
    assert [len(s["files"]) for s in t["styles"]] == [2, 2, 2, 2]
    [file] = [o["file"] for g in t["groups"] for r in g["rows"] for o in r["odd"]]
    assert file.endswith("Office/TestSans-Medium.otf")


def test_web_copies_are_not_styles_of_their_own(tmp_path):
    fk.family(tmp_path, styles=WEIGHTS)
    files = [[f.split("/", 1)[1] for f in s["files"]] for s in table(tmp_path, only=["glyphs."])["styles"]]
    assert files == [[f"Desktop/TestSans-{w}.ttf", f"Web/TestSans-{w}.woff2"] for w in WEIGHTS]  # the one that opens fast comes first


def test_sources_have_a_table_of_their_own(tmp_path):
    fk.family(tmp_path, styles=WEIGHTS, web=False)
    for s in WEIGHTS:
        ufokit.ufo(os.path.join(tmp_path, "sources", f"TestSans-{s}.ufo"), style=s, family="Test Sans")
    found = inspect(tmp_path, only=["glyphs."])["odd"]
    assert [{os.path.splitext(f)[1] for s in t["styles"] for f in s["files"]} for t in found] == [{".ttf"}, {".ufo"}]


def test_a_repeated_drawing_names_the_other_style(tmp_path):
    fk.family(tmp_path, styles=WEIGHTS, web=False, per_style={"Medium": {"shapes": {0x4F: fk.letter(0x4F, 400)}}})
    assert rows(table(tmp_path, only=["outline.other_style"])) == [("outline.other_style", "O", [("Regular", "the same drawing as in Medium"), ("Medium", "the same drawing as in Regular")])]


# ------------------------------------------------------------------ side by side

def beside(path, *items):
    bench.reset()
    facts = inventory.facts_for([(path, os.path.basename(path))])[0]
    return bench.call("beside", path, facts, {"items": [dict(of=of, how=how) for of, how in items]})


def test_glyphs_side_by_side(tmp_path):
    path = fk.build(os.path.join(tmp_path, "T.ttf"), fea=kerned(TV), chars=W + [0x301], widths={0x301: 0}, shapes={0x301: lambda pen: fk.box(pen, 700, -350, -250, 560)},
                    mutate=lambda font: scale_upem(font, 2000))
    one, pair, gone, mark = beside(path, ([0x54], ""), ([0x54, 0x56], "kern"), ([0x416], ""), ([0x301], ""))
    assert one["sides"] == [[1200, 100, 100]]  # the numbers in units of the font, the drawing in thousandths of the em
    assert one["k"] == 0.5 and (one["left"], one["width"]) == (0, 600)
    assert pair["kern"] == -180 and [i["x"] for i in pair["items"]] == [0, 510] and pair["width"] == 1110
    assert gone is None
    assert (mark["left"], mark["width"]) == (-350, 350)  # a combining mark stands beside its width, and is seen


def test_a_pair_of_glyphs_without_characters_is_kerned_too(tmp_path):
    fea = kerned(("uni0054", "uni0056.alt", -40))
    path = fk.build(os.path.join(tmp_path, "T.ttf"), fea=fea, extra_glyphs={"uni0056.alt": (600, fk.CAP)})
    [got] = beside(path, ([0x54, "uni0056.alt"], "kern"))
    assert got["kern"] == -40


def test_twins_show_the_numbers_of_both(tmp_path):
    path = fk.build(os.path.join(tmp_path, "T.ttf"), chars=W + CYRILLIC, widths={0x410: 612})
    [got] = beside(path, ([0x410, 0x41], ""))
    assert got["sides"] == [[612, 50, 62], [600, 50, 50]] and got["kern"] is None
