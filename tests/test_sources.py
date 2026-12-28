"""Sources: a UFO is read as it is, compiled as a compiler would, and never touched."""

import hashlib
import io
import json
import os
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

import fontkit as fk  # noqa: E402
import ufokit as uk  # noqa: E402
from core import inventory, sources  # noqa: E402
from core.inspection import run  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402


def facts(path):
    return inventory.facts_for(inventory.collect([str(path)]))


def font(path):
    (scratch, _), = inventory.collect([str(path)])
    return TTFont(scratch)


def shape(path, text, features=None):
    hb = pytest.importorskip("uharfbuzz")
    f = hb.Font(hb.Face(open(path, "rb").read()))
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(f, buf, features or {})
    names = TTFont(path).getGlyphOrder()
    return [(names[i.codepoint], p.x_advance, p.x_offset, p.y_offset) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]


def tree(folder):
    return {os.path.relpath(os.path.join(r, f), folder): hashlib.sha256(open(os.path.join(r, f), "rb").read()).hexdigest()
            for r, _, fs in os.walk(folder) for f in fs}


def test_a_source_reads_like_a_font_and_stays_untouched(tmp_path):
    path = uk.ufo(str(tmp_path / "Acme-Regular.ufo"))
    before = tree(path)
    f, = facts(path)
    assert f["path"] == "Acme-Regular.ufo" and f["format"] == "UFO" and "error" not in f
    assert f["style"]["family"] == "Test Source" and f["style"]["subfamily"] == "Regular"
    assert f["metrics"]["upm"] == 1000 and f["metrics"]["x_height"] == fk.XH
    assert {"kern", "mark", "mkmk"} <= set(f["layout"]["GPOS"]["features"]) and f["layout"]["GSUB"]["features"] == ["ss01"]
    assert sources.TABLE not in f["tables"]
    run(inventory.collect([path]))
    assert tree(path) == before


@pytest.mark.parametrize("version", [2, 3])
def test_kerning_marks_and_features_work_in_the_scratch_font(tmp_path, version):
    (scratch, _), = inventory.collect([uk.ufo(str(tmp_path / "A.ufo"), version=version)])
    # group to group, glyph to group, glyph to glyph
    assert [g[1] for g in shape(scratch, "OV")] == [580, 600]
    assert [g[1] for g in shape(scratch, "QW")] == [580, 600]
    assert [g[1] for g in shape(scratch, "AWAT")] == [540, 600, 550, 600]
    # the acute hangs on the anchor of the letter, a second one on the first
    e = shape(scratch, "x\u0301e\u0301\u0301")
    assert e[1][2:] == (0, 0)                                  # x offers no anchor
    assert e[2][0] == "uni00E9" or (e[3][2], e[3][3]) == (-300, -200)
    assert shape(scratch, "A", {"ss01": True})[0][0] == "uni0041.ss01"


def test_exceptions_win_over_groups(tmp_path):
    kerning = {"public.kern1.O": {"public.kern2.V": -20, "uni0056": -5}, "uni0051": {"public.kern2.V": 30}, "uni004F": {"uni0057": 7}}
    (scratch, _), = inventory.collect([uk.ufo(str(tmp_path / "A.ufo"), kerning=kerning)])
    got = {t: shape(scratch, t)[0][1] - 600 for t in ("OV", "OW", "QV", "QW")}
    # UFO: glyph + glyph, glyph + group, group + glyph, group + group
    assert got == {"OV": -5, "OW": 7, "QV": 30, "QW": 30}


def test_right_to_left_kerning_moves_the_letters(tmp_path):
    chars = fk.western() + [0x5D0, 0x5D5]
    (scratch, _), = inventory.collect([uk.ufo(str(tmp_path / "H.ufo"), chars=chars, groups={}, kerning={"uni05D0": {"uni05D5": -40}})])
    assert sum(g[1] for g in shape(scratch, "\u05d0\u05d5")) == 1160


def test_letters_are_kerned_past_their_marks(tmp_path):
    kerning = {"public.kern1.O": {"public.kern2.V": -20}, "uni0078": {"uni0301": 15}}
    (scratch, _), = inventory.collect([uk.ufo(str(tmp_path / "A.ufo"), kerning=kerning)])
    assert [g[1] for g in shape(scratch, "Q\u0301V")] == [580, 0, 600]
    assert shape(scratch, "x\u0301")[0][1] == 615


def test_the_designers_own_kern_feature_is_not_doubled(tmp_path):
    (scratch, _), = inventory.collect([uk.ufo(str(tmp_path / "A.ufo"), fea="feature kern { pos uni0041 uni0056 -99; } kern;\n")])
    assert shape(scratch, "AV")[0][1] == 501 and shape(scratch, "OV")[0][1] == 600


def test_curves_stay_what_they_are(tmp_path):
    def cubic(gs):
        gs["uni004F"]["contours"] = [[(300, 0, "curve"), (450, 0, None), (550, 150.5, None), (550, 350, "curve"), (550, 550, None), (450, 700, None), (300, 700, "curve"),
                                      (150, 700, None), (50, 550, None), (50, 350, "curve"), (50, 150, None), (150, 0, None)]]

    def quadratic(gs):
        gs["uni004F"]["contours"] = [[(50, 0, "line"), (50, 700, "line"), (550, 700, None), (550, 0, "qcurve")]]
    a = font(uk.ufo(str(tmp_path / "A.ufo"), change=cubic))
    b = font(uk.ufo(str(tmp_path / "B.ufo"), change=quadratic))
    assert "CFF " in a and "glyf" in b
    from fontTools.pens.recordingPen import RecordingPen
    pen = RecordingPen()
    a.getGlyphSet()["uni004F"].draw(pen)
    assert ((450, 0), (550, 150.5), (550, 350)) in [args for op, args in pen.value if op == "curveTo"]


def test_not_exported_glyphs_are_drawn_into_the_others(tmp_path):
    def change(gs):
        gs["_part"] = dict(width=0, contours=[uk.rect()])
        gs["uni0042"] = dict(width=600, unicodes=[0x42], components=[("_part", {})])
    f = font(uk.ufo(str(tmp_path / "A.ufo"), change=change, lib={"public.skipExportGlyphs": ["_part"]}))
    assert "_part" not in f.getGlyphOrder()
    assert f["CFF "].cff.topDictIndex[0].CharStrings["uni0042"].calcBounds(None) == (50, 0, 550, 700)


def test_what_is_not_like_the_others_is_seen_in_a_source(tmp_path):
    """The places are read from the compiled scratch font, so components, anchors and the units of the em work as in a built font."""
    def slips(gs):
        base, (acute, _) = gs["uni00E9"]["components"]
        gs["uni00E9"]["components"] = [base, (acute, {"xOffset": 360, "yOffset": -200})]
        gs["uni0029"]["contours"] = [uk.rect(50, -6, 550, fk.CAP - 6)]
        gs["uni00D7"]["width"] = fk.WIDTH + 12
        gs["uni006E"]["contours"] = [uk.rect(50, 8, 550, fk.XH)]
        gs["uni0048"]["contours"] = [[(50, 0, "line"), (550, 0, "line"), (550, fk.CAP, "line"), (52, fk.CAP, "line")]]
        gs["uni0061"]["anchors"] = [("top", 345, fk.XH)]
    path = uk.ufo(str(tmp_path / "A.ufo"), change=slips)
    ids = ["glyphs.accents", "glyphs.brackets", "glyphs.sign_widths", "outline.zones", "outline.near_straight", "layout.anchors"]
    said = {i["check"]: i for i in run(inventory.collect([path]), only=ids)["issues"]}
    assert set(said) == set(ids) - {"layout.anchors"}  # six ready letters with an acute: too few to say how the anchors should lie
    # the other masters can
    shutil.rmtree(path)
    for style, change in (("Light", None), ("Regular", None), ("Medium", slips), ("Bold", None)):
        uk.ufo(str(tmp_path / f"Acme-{style}.ufo"), style, change=change, info={"openTypeOS2WeightClass": fk.WEIGHTS[style]})
    result = run(inventory.collect([str(tmp_path)]), only=ids)
    said = {i["check"]: (i["files"], i["glyphs"]) for i in result["issues"]}
    assert set(said) == set(ids) and all(files == [f"{tmp_path.name}/Acme-Medium.ufo"] for files, _ in said.values())
    assert said["glyphs.accents"][1] == ["uni00E9 (U+00E9 é): 60 to the right of its place in the other styles"]
    assert said["layout.anchors"][1] == ["uni0061 (U+0061 a): the accent lands 45 to the right of its place in the other styles"]


def test_a_fault_of_a_base_is_told_once(tmp_path):
    """The scratch font has components drawn out: an outline finding in 'a' must not come back with every accented a."""
    def doubled(gs):
        c = gs["uni0061"]["contours"][0]
        c.insert(1, c[0])
    r = run(inventory.collect([uk.ufo(str(tmp_path / "A.ufo"), change=doubled)]), only=["outline.zero_length"])
    issue, = r["issues"]
    assert [g.split()[0] for g in issue["glyphs"]] == ["uni0061"]


def test_checks_of_fonts_and_of_sources_keep_apart(tmp_path):
    uk.ufo(str(tmp_path / "set" / "A.ufo"))
    fk.build(str(tmp_path / "set" / "TestSans-Regular.ttf"))
    r = run(inventory.collect([str(tmp_path / "set")]))
    assert not r["errors"], r["errors"]
    at = {c: i for i, c in enumerate(r["matrix"]["checks"])}
    cells = dict(zip(r["matrix"]["files"], r["matrix"]["cells"]))
    for check in ("names.required", "sfnt.header", "external.ots", "os2.weight_class", "release.formats", "names.unique"):
        assert cells["set/A.ufo"][at[check]] == "—", check
    for check in ("source.features", "source.font_info", "source.fractional"):
        assert cells["set/A.ufo"][at[check]] != "—" and cells["set/TestSans-Regular.ttf"][at[check]] == "—", check
    assert not any("A.ufo" in f for i in r["issues"] if i["check"].startswith(("names.", "sfnt.", "release.")) for f in i["files"])
    assert any("source" in t for t in r["summary"]["verdict"]["limits"])


# ------------------------------------------------------------------ what is handed over

def test_archives_whatever_they_are_called(tmp_path):
    home = uk.ufo(str(tmp_path / "Acme-Regular.ufo"))
    want, = facts(home)
    os.makedirs(tmp_path / "z")
    for name, top in (("Acme-Regular.ufo.zip", True), ("Acme-Regular.ufoz", False), ("Acme-Regular.ufo", False)):
        f, = facts(uk.zipped(home, str(tmp_path / "z" / name), keep_top=top))
        assert f["path"] == "Acme-Regular.ufo" and f["sha256"] == want["sha256"], name


def test_an_archive_of_fonts_is_a_folder(tmp_path):
    folder = tmp_path / "Delivery"
    fk.build(str(folder / "Desktop" / "TestSans-Regular.ttf"))
    f, = facts(uk.zipped(str(folder), str(tmp_path / "d.zip")))
    assert f["path"] == "Delivery/Desktop/TestSans-Regular.ttf" and f["format"] == "TTF"


def test_an_archive_cannot_write_outside(tmp_path):
    import zipfile
    p = str(tmp_path / "bad.zip")
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("../../evil.ttf", b"x")
        z.writestr("/abs/evil.ttf", b"x")
    for scratch, _ in inventory.collect([p]):
        assert os.path.realpath(scratch).startswith(os.path.realpath(sources._scratch_folder()))
    assert not (tmp_path.parent / "evil.ttf").exists()


def test_broken_sources_are_named_not_fatal(tmp_path):
    cases = {
        "empty": dict(files={"glyphs/contents.plist": None}),
        "nometa": dict(files={"metainfo.plist": None}),
        "old": dict(files={"metainfo.plist": b'<?xml version="1.0"?><plist version="1.0"><dict><key>formatVersion</key><integer>1</integer></dict></plist>'}),
        "damaged": dict(files={"fontinfo.plist": b"<plist><dict>"}),
    }
    for name, kw in cases.items():
        uk.ufo(str(tmp_path / "s" / f"{name}.ufo"), **kw)
    (tmp_path / "s" / "x.designspace").write_text("not xml")
    r = run(inventory.collect([str(tmp_path / "s")]), level="designer")
    assert not r["errors"], r["errors"]
    said = {i["files"][0]: i["summary"] for i in r["issues"] if i["check"] == "file.readable"} | {
        f: i["measured_by_file"].get(f, i["measured"]) for i in r["issues"] if i["check"] == "file.readable" for f in i["files"]}
    assert "contents.plist" in said["s/empty.ufo"] and "metainfo.plist" in said["s/nometa.ufo"]
    assert "UFO 1" in said["s/old.ufo"] and "fontinfo.plist" in said["s/damaged.ufo"] and "designspace" in said["s/x.designspace"]


def test_a_designspace_alone_finds_its_masters(tmp_path):
    home = uk.project(str(tmp_path))
    paths = [r for _, r in inventory.collect([os.path.join(home, "TestSource.designspace")])]
    assert paths == ["masters/TestSource-Bold.ufo", "masters/TestSource-Regular.ufo"]
    shutil.rmtree(os.path.join(home, "masters"))
    f, = facts(os.path.join(home, "TestSource.designspace"))
    assert f["path"].endswith(".designspace") and "whole folder" in f["error"]


def test_included_feature_files(tmp_path):
    (tmp_path / "fea").mkdir()
    (tmp_path / "fea" / "alt.fea").write_text(uk.FEA)
    path = uk.ufo(str(tmp_path / "A.ufo"), fea="# own\ninclude(fea/alt.fea);\nfeature ss02 {\n  sub uni0042 by nothing;\n} ss02;\n")
    error = facts(path)[0]["source"]["features"]["error"]
    assert error["where"] == "features.fea, line 4" and error["glyphs"] == ["nothing"]
    uk.ufo(path, fea="include(fea/alt.fea);\n")
    f, = facts(path)
    assert f["source"]["features"]["error"] is None and f["layout"]["GSUB"]["features"] == ["ss01"]
    uk.ufo(path, fea="include(gone.fea);\n")
    assert "gone.fea" in facts(path)[0]["source"]["features"]["error"]["text"]


def test_masters_in_layers_and_turned_start_points(tmp_path):
    def turn(gs):
        c = gs["uni0042"]["contours"][0]
        c[0] = (c[0][0], c[0][1], "curve")
        gs["uni0042"]["contours"] = [c[1:] + c[:1]]

    def curve(gs):
        c = gs["uni0042"]["contours"][0]
        c[0] = (c[0][0], c[0][1], "curve")
    home = uk.project(str(tmp_path), regular=dict(change=curve), bold=dict(change=turn))
    v = next(f for f in facts(home) if f["source"]["designspaces"])
    assert v["source"]["designspaces"][0]["differ"] == {"uni0042": [["Bold", "contour 1: another start point"]]}


def test_scratch_fonts_do_not_depend_on_the_day(tmp_path):
    path = uk.ufo(str(tmp_path / "A.ufo"))
    head = font(path)["head"]
    assert (head.created, head.modified) == (3600000000, 3600000000)
    a, b = (open(inventory.collect([path])[0][0], "rb").read() for _ in range(2))
    assert a == b


def test_the_scratch_font_sets_text_like_a_real_compiler(tmp_path):
    """fontmake's compiler, where it is installed: the same advances and the same places of the marks."""
    ufo2ft, ufolib2 = pytest.importorskip("ufo2ft"), pytest.importorskip("ufoLib2")
    path = uk.ufo(str(tmp_path / "A.ufo"))
    (scratch, _), = inventory.collect([path])
    real = str(tmp_path / "real.otf")
    ufo2ft.compileOTF(ufolib2.Font.open(path), removeOverlaps=False).save(real)
    for text in ("AVATAR OVQW", "Q\u0301V A\u0301V", "A\u0301E\u0301\u0301o\u0301", "x\u0301"):
        assert shape(scratch, text) == shape(real, text), text
