"""Comparison of two builds (core/snapshot.py, core/changes.py): what is told, and what is no change at all."""

import json
import os
import subprocess
import sys

import pytest
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import ttProgram

import fontkit as fk
import ufokit as uk
from core import changes, changes_html, inventory, snapshot
from core.fontview import FontView
from core.inspection import run
from test_bench import ALTS, KERNING, SWAPS
from test_checks import LANGS, W, one

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def side(*paths, inspect=False, saved=False):
    found = inventory.collect(list(map(str, paths)))
    facts = inventory.facts_for(found)
    result = run(found, facts=[dict(f) for f in facts], today="2026-01-01") if inspect else None
    views = [FontView(p, f) for (p, _), f in zip(found, facts)]
    return changes.Side(saved=json.loads(json.dumps(snapshot.take(views, result)))) if saved else changes.Side(views, result)


def compared(old, new, **how):
    r = changes.compare(side(old, **how), side(new, **how), today="2026-01-01")
    changes_html.render(r)
    return r


def two(tmp_path, old, new):
    """The same font built twice, with other arguments."""
    base = {"family": "Test Sans"}
    return one(tmp_path / "old", **{**base, **old}), one(tmp_path / "new", **{**base, **new})


def keys(r, level=None):
    return {w["key"] for w in r["warnings"] if level in (None, w["level"])}


# ------------------------------------------------------------------ no change

@pytest.mark.parametrize("saved", (False, True))
def test_the_same_build_has_no_changes(tmp_path, saved):
    old, new = two(tmp_path, {"fea": KERNING}, {"fea": KERNING})
    r = compared(old, new, saved=saved)
    assert not r["warnings"] and not r["styles"][0]["changed"] and r["notes"].startswith("- No changes")


def test_kerning_written_another_way_is_no_change(tmp_path):
    pairs = LANGS + "feature kern { pos uni0041 uni0056 -80; pos uni0041 uni0057 -50; pos uni00C1 uni0056 -50; pos uni00C1 uni0057 -50; } kern;\n"
    classes = LANGS + "@A = [uni0041 uni00C1]; feature kern { pos uni0041 uni0056 -80; pos @A [uni0056 uni0057] -50; } kern;\n"
    r = compared(*two(tmp_path, {"fea": pairs}, {"fea": classes}))
    assert r["styles"][0]["kerning"]["pairs"] == 0 and "kerning" not in keys(r)


def test_another_starting_point_is_no_change():
    contour = [("lineTo", (0, 0), (100, 0)), ("curveTo", (100, 0), (150, 0), (150, 50), (100, 100)), ("lineTo", (100, 100), (0, 0))]
    assert snapshot.turned(contour) == snapshot.turned(contour[1:] + contour[:1]) == snapshot.turned(contour[2:] + contour[:2])
    assert snapshot.turned(contour) != snapshot.turned([("lineTo", (0, 0), (101, 0)), ("curveTo", (101, 0), (150, 0), (150, 50), (100, 100)), contour[2]])


# ------------------------------------------------------------------ kerning

def test_the_kerning_of_a_snapshot_is_what_harfbuzz_does(tmp_path):
    hb = pytest.importorskip("uharfbuzz")
    path = one(tmp_path, fea=KERNING)
    s = side(path)
    kern = changes.Kern(s.full(*[(n, k) for n, ks in s.styles.items() for k in ks][0])["kerning"])
    font, view = hb.Font(hb.Face(hb.Blob.from_file_path(path))), s.views[os.path.basename(path)]
    for a in "AÁVWTHo":
        for b in "AÁVWTH":  # not "o": HarfBuzz 8 looks further for a second glyph without a class, 11 does not
            buf = hb.Buffer()
            buf.add_str(a + b)
            buf.guess_segment_properties()
            hb.shape(font, buf)
            x, y = view.cmap[ord(a)], view.cmap[ord(b)]
            assert buf.glyph_positions[0].x_advance - view.widths[x] == kern(x, y), a + b


def test_changed_kerning_moves_text(tmp_path):
    r = compared(*two(tmp_path, {"fea": KERNING}, {"fea": KERNING.replace("-50", "-60")}))
    k = r["styles"][0]["kerning"]
    assert k["pairs"] == 3 and k["groups"][0]["old"] == -50 and k["groups"][0]["new"] == -60  # A V stays an exception
    assert keys(r) == {"kerning", "version_same"}
    r = compared(*two(tmp_path, {}, {"fea": KERNING}))
    assert r["styles"][0]["kerning"]["pairs"] == 6


# ------------------------------------------------------------------ glyphs

@pytest.mark.parametrize("saved", (False, True))
def test_a_redrawn_glyph_and_its_width(tmp_path, saved):
    shapes = {"uni0041": lambda pen: fk.box(pen, 730)}
    r = compared(*two(tmp_path, {}, {"shapes": shapes, "widths": {"uni0042": 640}}), saved=saved)
    s = r["styles"][0]
    assert [d["glyph"] for d in s["glyphs"]["redrawn"]] == ["uni0041"]
    assert s["glyphs"]["widths"] == [["uni0042", 600, 640]]
    assert "widths" in keys(r, "moves") and not keys(r, "breaks")
    d = s["glyphs"]["redrawn"][0]
    if saved:
        assert d["shift"] is None and d["box"] == 30 and "paths" not in d
    else:
        assert d["shift"] == 30 and all(d["paths"])
    assert any(t["lang"] == "en" and t["new"] - t["old"] == 40 for t in s["texts"]) is ("B" in changes.SENTENCES["en"])


def test_a_unit_of_rounding_stands_apart(tmp_path):
    s = compared(*two(tmp_path, {}, {"shapes": {"uni0041": lambda pen: fk.box(pen, 701)}}))["styles"][0]
    assert s["glyphs"]["rounding"] == ["uni0041"] and not s["glyphs"]["redrawn"]


def test_equal_bytes_are_not_drawn_and_change_nothing_in_the_answer(tmp_path, monkeypatch):
    """The short way over the bytes of TrueType glyphs says what the long way over the drawings says."""
    def accent(font, dy, top=fk.CAP):
        pen = TTGlyphPen(None)
        fk.box(pen, top)
        font["glyf"]["uni0041"] = pen.glyph()
        pen = TTGlyphPen(font.getGlyphSet())
        pen.addComponent("uni0041", (1, 0, 0, 1, 0, 0))
        pen.addComponent("uni00B4", (0.5, 0, 0, 0.5, 0, dy))
        font["glyf"]["uni00C1"] = pen.glyph()
        pen = TTGlyphPen(font.getGlyphSet())
        pen.addComponent("uni0041", (1, 0, 0, 1, 0, 0))
        pen.addComponent("uni00A8", (1, 0, 0, 1, 0, 0))
        font["glyf"]["uni00C4"] = pen.glyph()

    def later(font, top=fk.CAP):
        accent(font, 230, top)  # another place of the accent
        glyf, hmtx = font["glyf"], font["hmtx"].metrics
        hints = glyf["uni0042"].program = ttProgram.Program()  # hinting is no part of the drawing
        hints.fromBytecode([0xB0, 0x01, 0x21])
        hmtx["uni0043"] = (hmtx["uni0043"][0], hmtx["uni0043"][1] + 12)  # the same points stand elsewhere
        pen = TTGlyphPen(None)  # the same drawing from another point on
        for n, at in enumerate([(50, fk.CAP), (550, fk.CAP), (550, 0), (50, 0)]):
            (pen.lineTo if n else pen.moveTo)(at)
        pen.closePath()
        glyf["uni0044"] = pen.glyph()
    drawn, shape = [], snapshot._shape
    monkeypatch.setattr(snapshot, "_shape", lambda gs, name: drawn.append(name) or shape(gs, name))
    extra = {"glyph00901": (500, 400), "glyph00902": (520, 300)}
    for n, (top, redrawn) in enumerate(((fk.CAP, ["uni00C1", "uni0043"]), (fk.CAP + 40, ["uni00C1", "uni0041", "uni00C4", "uni0043"]))):
        old, new = two(tmp_path / str(n), {"extra_glyphs": extra, "mutate": lambda f: accent(f, 200)},
                       {"extra_glyphs": dict(reversed(extra.items())), "mutate": lambda f: later(f, top)})
        drawn.clear()
        short = compared(old, new)
        few = set(drawn)
        with monkeypatch.context() as m:
            m.setattr(snapshot, "shared", lambda a, b: ({}, {}))
            assert compared(old, new) == short
        g = short["styles"][0]["glyphs"]
        assert sorted(d["glyph"] for d in g["redrawn"]) == sorted(redrawn) and not g["gone"] and not g["added"]
        assert few <= {*redrawn, "uni0044"} and len(set(drawn)) > 200


def test_characters_added_and_gone(tmp_path):
    r = compared(*two(tmp_path, {"chars": W + [0x416]}, {"chars": W + [0x411, 0x20BD]}))
    s = r["styles"][0]
    assert s["characters"] == {"added": [0x411, 0x20BD], "gone": [0x416]}
    assert "characters" in keys(r, "breaks")
    assert "Added 2 characters: Б ₽" in r["notes"]


def test_a_renamed_glyph_is_the_same_glyph(tmp_path):
    old, new = two(tmp_path, {"fea": KERNING}, {"fea": KERNING})
    font = TTFont(new)
    order = ["A" if n == "uni0041" else n for n in font.getGlyphOrder()]
    font.close()
    font = TTFont(new)
    font["post"].formatType, font["post"].extraNames, font["post"].mapping = 2.0, [], {}
    font.setGlyphOrder(order)
    font.save(new)
    s = compared(old, new)["styles"][0]
    assert s["glyphs"]["renamed"] == [["uni0041", "A"]]
    assert not s["glyphs"]["redrawn"] and not s["kerning"]["pairs"] and not s["characters"]["gone"]


def test_numbered_glyphs_are_matched_by_code_and_drawing():
    old = {"cid00001": [[0x41], 600, "a", None, 0], "cid00002": [[], 500, "x", None, 0], "cid00003": [[0x42], 600, "b", None, 0]}
    new = {"cid00001": [[0x41], 600, "a", None, 0], "cid00002": [[0x43], 610, "c", None, 0], "cid00003": [[], 500, "x", None, 0], "cid00004": [[0x42], 600, "b", None, 0]}
    names, gone, added = changes.match(old, new)
    assert names == {"cid00001": "cid00001", "cid00002": "cid00003", "cid00003": "cid00004"} and not gone and added == ["cid00002"]


# ------------------------------------------------------------------ names, metrics, features, marks

def test_other_names_break_documents(tmp_path):
    r = compared(*two(tmp_path, {}, {"family": "Test Sans Pro"}))
    assert {"postscript", "family"} <= keys(r, "breaks")
    assert r["styles"][0]["was"] == "Test Sans Regular" and not r["gone"]


def test_line_height_features_embedding_version(tmp_path):
    def change(font):
        font["hhea"].ascent += 50
        font["OS/2"].fsType = 2
        font["head"].fontRevision = 0.9
    r = compared(*two(tmp_path, {"extra_glyphs": ALTS, "fea": SWAPS}, {"extra_glyphs": ALTS, "fea": SWAPS.split("feature ss01")[0], "mutate": change}))
    assert {"features", "embedding"} <= keys(r, "breaks") and "lines" in keys(r, "moves") and "version" in keys(r)
    f = r["styles"][0]["features"]
    assert f["gone"] == ["ss01"] and f["rows"]["ss01"]["gone"] == [["uni0061", "uni0061.a"]]


def test_a_moved_anchor(tmp_path):
    fea = LANGS + "markClass uni0301 <anchor 0 500> @T;\nfeature mark { pos base uni0061 <anchor 300 %d> mark @T; pos base uni0065 <anchor 300 500> mark @T; } mark;\n"
    chars = W + [0x301]
    r = compared(*two(tmp_path, {"chars": chars, "fea": fea % 500}, {"chars": chars, "fea": fea % 520}))
    assert r["styles"][0]["marks"]["moved"] == [{"glyph": "uni0061", "marks": ["uni0301"], "by": [0, 20]}]
    assert "marks_moved" in keys(r)


def test_other_units_per_em(tmp_path):
    from fontTools.ttLib.scaleUpem import scale_upem
    r = compared(*two(tmp_path, {"fea": KERNING}, {"fea": KERNING, "mutate": lambda f: scale_upem(f, 2000)}))
    s = r["styles"][0]
    assert "upm" in keys(r) and not keys(r, "breaks") and not keys(r, "moves")
    assert not s["glyphs"]["redrawn"] and not s["glyphs"]["widths"] and not s["kerning"]["pairs"]


# ------------------------------------------------------------------ styles and variable fonts

def test_styles_gone_and_added(tmp_path):
    fk.family(str(tmp_path / "old"), styles=("Regular", "Bold"))
    fk.family(str(tmp_path / "new"), styles=("Regular", "Black"))
    r = compared(tmp_path / "old", tmp_path / "new")
    assert r["gone"] == ["Test Sans Bold"] and r["added"] == ["Test Sans Black"]
    assert r["warnings"][0]["key"] == "styles" and len(r["styles"]) == 1  # the web copy is the same style


def test_a_variable_font_is_compared_at_the_ends_of_its_axes(tmp_path):
    fk.variable(str(tmp_path / "old"), statics=False)
    fk.variable(str(tmp_path / "new"), statics=False, bold_shapes={0x41: lambda pen: fk.box(pen, 660, left=40)})
    r = compared(tmp_path / "old", tmp_path / "new")
    d = r["styles"][0]["glyphs"]["redrawn"]
    assert [(x["glyph"], x["at"]) for x in d] == [("uni0041", "wght 700")] and d[0]["shift"] > 1


def test_an_axis_that_lost_its_end(tmp_path):
    from fontTools.varLib.instancer import instantiateVariableFont
    old = [p for p in fk.variable(str(tmp_path / "old"), statics=False) if p.endswith("VF.ttf")][0]
    font = instantiateVariableFont(TTFont(old), {"wght": (400, 600)})
    font["fvar"].instances = font["fvar"].instances[:1]
    os.makedirs(tmp_path / "new")
    font.save(tmp_path / "new" / os.path.basename(old))
    assert {"range", "instances"} <= keys(compared(old, tmp_path / "new"), "breaks")


# ------------------------------------------------------------------ sources, findings, files

def test_a_source_against_a_later_state_of_it(tmp_path):
    old = uk.ufo(str(tmp_path / "old" / "A.ufo"), kerning={"public.kern1.O": {"public.kern2.V": -20}})
    new = uk.ufo(str(tmp_path / "new" / "A.ufo"), kerning={"public.kern1.O": {"public.kern2.V": -30}})
    s = compared(old, new)["styles"][0]
    assert s["kerning"]["pairs"] == 4 and not s["glyphs"]["redrawn"] and not s["names"]


def test_findings_new_changed_fixed(tmp_path):
    old, new = two(tmp_path, {"widths": {"uni0031": 610}}, {"widths": {"uni0032": 610, "uni0033": 610}, "mutate": lambda f: setattr(f["OS/2"], "usWinAscent", 100)})
    f = compared(old, new, inspect=True)["findings"]
    assert f["alike"] and f["same"]
    assert "metrics.win_clipping" in {x["check"] for x in f["new"]} or f["new"]
    seen = [x["check"] for part in ("new", "changed", "same") for x in f[part]]
    assert len(seen) == len(run(inventory.collect([new]), today="2026-01-01")["issues"])


def test_a_snapshot_against_fonts_says_the_same(tmp_path):
    old, new = two(tmp_path, {"fea": KERNING}, {"fea": KERNING.replace("-50", "-60"), "widths": {"uni0042": 640}})
    live = changes.compare(side(old), side(new), today="2026-01-01")
    saved = changes.compare(side(old, saved=True), side(new), today="2026-01-01")
    for r in (live, saved):
        r["old"].pop("snapshot"), r.pop("drawings")
    assert live == saved


def test_what_is_not_a_snapshot_is_refused():
    for data in ([], {}, {"schema": "fontqa/issues 1"}, {"schema": "fontqa/build 99", "core": "9"}):
        with pytest.raises(snapshot.SnapshotError):
            changes.Side(saved=data)


def test_the_terminal_commands(tmp_path):
    old, new = two(tmp_path, {}, {"widths": {"uni0042": 640}})
    core = lambda *a: subprocess.run([sys.executable, "-m", "core", *map(str, a)], cwd=ROOT, capture_output=True, text=True)
    saved = tmp_path / "build.fontqa.json"
    assert core("snapshot", old, "-o", saved).returncode == 0
    r = core("changes", saved, new, "--out", tmp_path / "out")
    assert r.returncode == 0 and "Moves text: Advance widths changed" in r.stdout
    assert {"changes.html", "changes.json", "release-notes.txt"} <= set(os.listdir(tmp_path / "out"))
    r = core("changes", tmp_path / "out" / "changes.json", new, "--out", tmp_path / "out")
    assert r.returncode == 2 and "not a build snapshot" in r.stderr
