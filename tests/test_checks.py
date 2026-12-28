"""Every check fires on a font broken for it, and stays silent on the clean set.

CASES maps a check id to a function that builds broken fonts in a folder and
may return inputs for the run (ots, fontbakery, font_json) or `expect`, a text
the finding's summary must contain. A new check needs a case here: the
coverage test fails otherwise.
"""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

import fontkit as fk  # noqa: E402
import ufokit as uk  # noqa: E402
from core import inventory  # noqa: E402
from core.checks import load_all  # noqa: E402
from core.inspection import run  # noqa: E402

W = fk.western()
ASCII = list(range(0x20, 0x7F))
CYRILLIC = list(range(0x410, 0x450))
RUSSIAN = sorted([*CYRILLIC, 0x401, 0x451])
DIGITS_TF = {f"uni{c:04X}.tf": (fk.WIDTH, fk.CAP) for c in range(0x30, 0x3A)}
TNUM = "feature tnum {\n" + "".join(f"  sub uni{c:04X} by uni{c:04X}.tf;\n" for c in range(0x30, 0x3A)) + "} tnum;\n"
LANGS = "languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"
KERN = "feature kern { pos uni0041 uni0056 -50; } kern;\n"
FEA_CLEAN = (LANGS + "markClass uni0301 <anchor 300 700> @top;\n"
             "feature aalt { feature tnum; } aalt;\n" + TNUM + KERN +
             "feature mark { pos base uni0041 <anchor 300 700> mark @top; } mark;\n"
             "table GDEF { GlyphClassDef [uni0041], , [uni0301], ; } GDEF;\n")


def add_legacy_kern(font):
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables._k_e_r_n import KernTable_format_0
    table = newTable("kern")
    table.version = 0
    sub = KernTable_format_0()
    sub.version, sub.coverage, sub.format, sub.tupleIndex = 0, 1, 0, None
    sub.kernTable = {("uni0041", "uni0056"): -50}
    table.kernTables = [sub]
    font["kern"] = table


def one(folder, name="TestSans-Regular.ttf", line="Desktop", **kw):
    return fk.build(os.path.join(folder, line, name), **kw)


def features_font(folder, **kw):
    """One font with tnum, aalt, kern (GPOS and legacy), mark and a combining mark."""
    args = dict(family="Test Feat", chars=W + [0x301], widths={0x301: 0}, extra_glyphs=DIGITS_TF,
                fea=FEA_CLEAN, mutate=add_legacy_kern)
    args.update(kw)
    return one(folder, "TestFeat-Regular.ttf", **args)


def inspect(folder, only=None, level="engineer", **ctx):
    paths = inventory.collect([str(folder)])
    verdict = ctx.pop("ots", "ok")  # one OTS verdict for every file
    ctx["ots"] = {rel: verdict for _, rel in paths}
    return run(paths, only=only, level=level, **ctx)


# ------------------------------------------------------------------ broken fonts

def _quad_bulge(pen):
    pen.moveTo((50, 0))
    pen.qCurveTo((300, 900), (550, 0))
    pen.closePath()


def _doubled_point(pen):
    pen.moveTo((50, 0))
    pen.lineTo((50, 700))
    pen.lineTo((50, 700))
    pen.lineTo((550, 700))
    pen.lineTo((550, 0))
    pen.closePath()


def _counterclockwise(pen):
    pen.moveTo((50, 0))
    pen.lineTo((550, 0))
    pen.lineTo((550, 700))
    pen.lineTo((50, 700))
    pen.closePath()


def _quad_ring(pen, reverse_outer=False):
    """An O of curves whose counter is nearly as large as the letter: the control points of the inner contour lie
    outside the outer curve, as in the zero of a real font."""
    def ellipse(rx, ry, clockwise):
        k, cx, cy = 0.4142, 300, 350
        ring = [(rx, 0), (rx, k * ry), (k * rx, ry), (0, ry), (-k * rx, ry), (-rx, k * ry),
                (-rx, 0), (-rx, -k * ry), (-k * rx, -ry), (0, -ry), (k * rx, -ry), (rx, -k * ry)]
        ring = [(round(cx + x), round(cy + y)) for x, y in ring]
        if clockwise:
            ring = [ring[0]] + ring[:0:-1]
        pen.moveTo(ring[0])
        for i in range(0, 12, 3):
            pen.qCurveTo(ring[i + 1], ring[i + 2], ring[(i + 3) % 12])
        pen.closePath()
    ellipse(250, 350, not reverse_outer)
    ellipse(236, 336, reverse_outer)


def _filled_ring(pen):
    """A counter that runs the way of the letter: black instead of white."""
    fk.box(pen, 700)
    fk.box(pen, 600, 150, 450, 100)


def _twice(pen):
    fk.box(pen, 700)
    fk.box(pen, 700)


def _crossed(pen):
    fk.box(pen, 700, 50, 350)
    fk.box(pen, 500, 250, 550, 200)


def _with_spike(pen):
    """A box with a line that goes out and comes back along itself."""
    pen.moveTo((50, 0))
    pen.lineTo((50, 700))
    pen.lineTo((300, 700))
    pen.lineTo((300, 790))
    pen.lineTo((300, 700))
    pen.lineTo((550, 700))
    pen.lineTo((550, 0))
    pen.closePath()


def _fractional(pen):
    pen.moveTo((50.5, 0))
    pen.lineTo((50.5, 700))
    pen.lineTo((550, 700))
    pen.lineTo((550, 0))
    pen.closePath()


def _rotated_start(pen):
    """The Bold master's box, starting from another corner."""
    pen.moveTo((570, 700))
    pen.lineTo((570, 0))
    pen.lineTo((30, 0))
    pen.lineTo((30, 700))
    pen.closePath()


def _default_instance(font):
    font["fvar"].instances[0].subfamilyNameID = font["name"].addName("Light")


def _same_instance_names(font):
    inst = font["fvar"].instances
    inst[1].subfamilyNameID = inst[0].subfamilyNameID


def _mac_name(font):
    font["name"].setName("Another Name", 1, 1, 0, 0)


def _localized(font):
    fk.set_name(font, 1, "测试", 0x804)
    fk.set_name(font, 2, "Regular", 0x804)


def _set(table, **fields):
    def mutate(font):
        for k, v in fields.items():
            setattr(font[table], k, v)
    return mutate


def _drop(table):
    def mutate(font):
        del font[table]
    return mutate


def _patch(path, tag, offset, data):
    """Overwrite bytes inside a table of a font file: damage a delivery the way a hand edit would."""
    import struct
    raw = bytearray(open(path, "rb").read())
    for i in range(struct.unpack(">H", raw[4:6])[0]):
        t, _, off, _ = struct.unpack(">4sIII", raw[12 + 16 * i:28 + 16 * i])
        if t.decode("latin-1") == tag:
            raw[off + offset:off + offset + len(data)] = data
    open(path, "wb").write(raw)
    return path


def _patch_header(folder):
    """searchRange (bytes 6–7 of the file) no longer matches the number of tables."""
    path = os.path.join(folder, "Desktop", "TestSans-Regular.ttf")
    raw = bytearray(open(path, "rb").read())
    raw[6:8] = b"\x00\x01"
    open(path, "wb").write(raw)


def _cut(folder, size):
    path = os.path.join(folder, "Desktop", "TestSans-Regular.ttf")
    raw = open(path, "rb").read()
    open(path, "wb").write(raw[:size])


def _no_windows_cmap(font):
    font["cmap"].tables = [t for t in font["cmap"].tables if (t.platformID, t.platEncID) != (3, 1)]


def _maxp_cff(font):
    font["maxp"].tableVersion = 0x00005000


def _bad_magic(font):
    font["head"].magicNumber = 0


def _moved_bearing(font):
    font["hmtx"]["uni0042"] = (fk.WIDTH, 90)


def _wide_axis(font):
    font["fvar"].axes[0].maxValue = 1500


def _still(font):
    """B does not change along the axis: its deltas are gone (the widths of the kit do not vary)."""
    font["gvar"].variations["uni0042"] = []


def kerned(*pairs):
    """Feature code with 25 pairs of digits, so that a style counts as kerned, and the pairs given."""
    plain = [(f"uni{a:04X}", f"uni{b:04X}", -30) for a in range(0x30, 0x35) for b in range(0x35, 0x3A)]
    return LANGS + "feature kern {\n" + "".join(f"  pos {a} {b} {x};\n" for a, b, x in [*plain, *pairs]) + "} kern;\n"


def _one_dot(pen):
    """ë that has lost one of its dots; the kit draws an accent as one box, so the others get two."""
    fk.box(pen, fk.XH, 50, 450)
    fk.box(pen, 580, 190, 220, 520)
    fk.box(pen, 580, 280, 310, 520)


def anchored(**moved):
    """Feature code with an anchor for every vowel: in the middle and at the top, but for those in `moved`."""
    at = {**{c: (250, fk.XH) for c in "aeiou"}, **{c: (300, fk.CAP) for c in "AEIOU"}, **moved}
    return (LANGS + "markClass uni0301 <anchor 250 500> @top;\nfeature mark {\n"
            + "".join(f"  pos base {fk.gname(ord(c))} <anchor {x} {y}> mark @top;\n" for c, (x, y) in at.items()) + "} mark;\n")


TV = ("uni0054", "uni0056", -90)
ONUM = "feature onum {\n" + "".join(f"  sub uni{c:04X} by uni{c:04X}.tf;\n" for c in range(0x30, 0x39)) + "} onum;\n"
LIGATURES = LANGS + "feature liga { sub uni0066 uni0069 by f_l; } liga;\n"
THREE = ("Regular", "Medium", "Bold")


CASES = {
    # names
    "names.gdi_length": lambda d: one(d, family="Test Sans With A Very Long Family Name"),
    "names.ribbi": lambda d: one(d, names={"styleName": "Light"}),
    "names.wws": lambda d: fk.family(d, styles=("Display Bold",)),
    "names.localized": lambda d: fk.family(d, styles=("Light",), mutate=_localized),
    "names.unique": lambda d: [one(d, "A.ttf"), one(d, "B.ttf")],
    "names.required": lambda d: one(d, mutate=lambda f: fk.drop_name(f, 5)),
    "names.postscript": lambda d: one(d, names={"psName": "Test Sans-Regular"}),
    "names.full_name_matches": lambda d: one(d, names={"fullName": "Test Sans Heavy"}),
    "names.full_name": lambda d: one(d, names={"fullName": "Test Sans " + "Very " * 12 + "Long"}),
    "names.version": lambda d: one(d, names={"version": "1.000"}),
    "names.mac_mirror": lambda d: one(d, mutate=_mac_name),
    "names.family_consistent": lambda d: fk.family(d, per_style={"Bold": {"names": {"copyright": "Someone else"}}}),
    "names.spaces": lambda d: one(d, names={"familyName": "Test  Sans"}),
    "tables.meta": lambda d: one(d, chars=ASCII + list(range(0x400, 0x500))),
    "tables.family_same": lambda d: fk.family(d, styles=THREE, web=False, per_style={"Bold": {"hinted": False}}),
    # character set and glyphs
    "charset.family_same": lambda d: fk.family(d, per_style={"Bold": {"chars": [c for c in W if c != 0x20AC]}}),
    "charset.case_pairs": lambda d: one(d, chars=[c for c in W if c != 0xE9]),
    "charset.store_minimum": lambda d: one(d, chars=[c for c in W if c != 0x20AC]),
    # a Windows-1252 font lacks ő ű: Hungarian is one step away
    "charset.nearly_complete": lambda d: one(d, chars=sorted(set(fk.western()) - {0xB5})),
    "charset.required": lambda d: (one(d), {"charsets": {"House Latin": {0x41, 0x20AC, 0x100}}})[1],
    "charset.languages_almost": lambda d: one(d),
    "glyphs.empty_mapped": lambda d: one(d, empty={0x41}),
    "glyphs.notdef": lambda d: one(d, shapes={".notdef": lambda pen: None}),
    "glyphs.spaces": lambda d: one(d, widths={0xA0: 400}),
    "glyphs.canonical_twins": lambda d: one(d, chars=sorted(set(__import__("fontkit").western()) | {0x212B}),
                                             shapes={0x212B: _counterclockwise}),
    "glyphs.tabular": lambda d: features_font(d, widths={0x301: 0, "uni0031.tf": 580}),
    "glyphs.mark_widths": lambda d: features_font(d, widths={0x301: 200}),
    "glyphs.mixed_up": lambda d: one(d, shapes={0xE8: fk.letter(0xE9)}),
    "glyphs.zero_width": lambda d: one(d, widths={0x42: 0}),
    "glyphs.bearings": lambda d: one(d, mutate=_moved_bearing),
    "widths.near_equal": lambda d: fk.family(d, styles=("Light", "Regular", "Bold"),
                                             per_style={"Light": {"widths": {0x41: 601}}}),
    # one is not like the others
    "glyphs.accents": lambda d: one(d, shapes={0xEB: _one_dot}),
    "glyphs.brackets": lambda d: one(d, shapes={0x29: lambda pen: fk.box(pen, fk.CAP + 20, bottom=20)}),
    "glyphs.sign_widths": lambda d: one(d, chars=sorted({*W, *map(ord, "−≠≤≥≈")}), widths={0x3D: 624}),
    "glyphs.script_twins": lambda d: one(d, chars=W + CYRILLIC, widths={0x410: 620}),
    "glyphs.same_sign": lambda d: fk.family(d, styles=THREE, web=False, per_style={"Bold": {"shapes": {0xB0: fk.letter(0xE9, 700)}}}),
    "outline.zones": lambda d: fk.family(d, styles=THREE, web=False, per_style={"Bold": {"shapes": {0x6E: lambda pen: fk.box(pen, fk.XH, bottom=8)}}}),
    "outline.near_straight": lambda d: one(d, shapes={0x48: lambda pen: fk.box(pen, fk.CAP, lean=2)}),
    "layout.anchors": lambda d: fk.family(d, styles=THREE, web=False, chars=W + [0x301], widths={0x301: 0}, fea=anchored(), per_style={"Medium": {"fea": anchored(e=(250, 650))}}),
    # outlines
    "outline.extrema": lambda d: one(d, shapes={0x4F: _quad_bulge}),
    "outline.direction": lambda d: one(d, shapes={0x4F: _counterclockwise}),
    "outline.overlap_leftovers": lambda d: one(d, shapes={0x4F: _with_spike}),
    "outline.zero_length": lambda d: one(d, shapes={0x41: _doubled_point}),
    "outline.filled": lambda d: one(d, shapes={0x4F: _filled_ring}),
    "outline.stray": lambda d: one(d, shapes={0x4F: _twice}),
    "outline.overlaps": lambda d: one(d, shapes={0x4F: _crossed}),
    "outline.other_style": lambda d: fk.family(d, web=False, per_style={"Bold": {"shapes": {0x4F: fk.letter(0x4F)}}}),
    "outline.fractional": lambda d: one(d, "TestSans-Regular.otf", cff=True, shapes={0x41: _fractional}),
    # layout
    "layout.kern_shadowed": lambda d: one(d, fea=LANGS + (
        "feature kern {\n  pos [uni0041 uni0056] [uni0041 uni0056] -50;\n  subtable;\n"
        "  pos [uni0041 uni0054] [uni0054 uni0059] -30;\n} kern;\n"), mutate=add_legacy_kern),
    "layout.kern_family": lambda d: fk.family(d, styles=THREE, web=False, fea=kerned(TV), per_style={"Medium": {"fea": kerned()}}),
    "layout.features_family": lambda d: fk.family(d, styles=THREE, web=False, extra_glyphs=DIGITS_TF, fea=LANGS + TNUM, per_style={"Bold": {"fea": LANGS + KERN}}),
    "layout.alternates": lambda d: one(d, extra_glyphs=DIGITS_TF, fea=LANGS + ONUM),
    "layout.ligatures": lambda d: one(d, extra_glyphs={"f_l": (900, fk.CAP)}, fea=LIGATURES),
    "layout.unreachable": lambda d: one(d, extra_glyphs={"uni0041.ss01": (fk.WIDTH, fk.CAP)}),
    "layout.aalt": lambda d: features_font(d, extra_glyphs=dict(DIGITS_TF, **{"uni0041.ss01": (fk.WIDTH, fk.CAP)}),
                                           fea=FEA_CLEAN + "feature ss01 { sub uni0041 by uni0041.ss01; } ss01;\n"),
    "layout.marks": lambda d: one(d, chars=W + [0x301], widths={0x301: 0}),
    "layout.scripts": lambda d: one(d, chars=W + CYRILLIC, fea=LANGS + KERN, mutate=add_legacy_kern),
    "layout.legacy_kern": lambda d: one(d, fea=LANGS + KERN),
    # table values
    "os2.weight_class": lambda d: one(d, "TestSans-Bold.ttf", style="Bold", os2={"usWeightClass": 400}),
    "os2.width_class": lambda d: one(d, os2={"usWidthClass": 3}),
    "os2.unicode_ranges": lambda d: one(d, mutate=_set("OS/2", ulUnicodeRange1=0)),
    "os2.codepage_ranges": lambda d: one(d, mutate=_set("OS/2", ulCodePageRange1=0)),
    "post.italic": lambda d: one(d, mutate=_set("post", italicAngle=-12)),
    "os2.average_width": lambda d: one(d, mutate=_set("OS/2", xAvgCharWidth=2400)),
    "os2.decoration": lambda d: one(d, os2={"yStrikeoutSize": 0}),
    "post.fixed_pitch": lambda d: one(d, mutate=_set("post", isFixedPitch=1)),
    "post.format": lambda d: one(d, "TestSans-Regular.woff2", line="Web", flavor="woff2"),
    "metrics.line_spacing": lambda d: one(d, mutate=_set("hhea", ascent=1200)),
    "metrics.use_typo": lambda d: one(d, os2={"fsSelection": 0x40}),
    "metrics.win_clipping": lambda d: one(d, os2={"usWinAscent": 500}),
    "metrics.x_cap_height": lambda d: one(d, os2={"sxHeight": 400}),
    "metrics.family_vertical": lambda d: fk.family(d, per_style={"Bold": {"os2": {"sTypoAscender": 850}}}),
    "tables.hinting": lambda d: one(d, hinted=False),
    # validators
    "external.ots": lambda d: (one(d), {"ots": "GPOS: failed to parse"})[1],
    "external.fontbakery": lambda d: (one(d), {"fontbakery": {"results": [
        {"check": "com.google.fonts/check/example", "status": "FAIL", "target": "(family)", "message": "broken"}]}})[1],
    # lineages and variable fonts
    "lineage.copies_agree": lambda d: [one(d), one(d, "TestSans-Regular.woff2", line="Web", flavor="woff2",
                                                   post_names=False, widths={0x41: 610})],
    "vf.default_instance": lambda d: fk.variable(d, mutate=_default_instance),
    "vf.instance_names": lambda d: fk.variable(d, mutate=_same_instance_names),
    "vf.stat": lambda d: fk.variable(d, mutate=_drop("STAT")),
    "vf.var_tables": lambda d: (fk.variable(d, mutate=_drop("HVAR")), {"expect": "No HVAR"})[1],
    "vf.interpolation": lambda d: fk.variable(d, statics=False, bold_shapes={0x41: _rotated_start}),
    "vf.axes": lambda d: fk.variable(d, statics=False, mutate=_wide_axis),
    "vf.frozen": lambda d: fk.variable(d, statics=False, mutate=_still),
    "vf.vs_static": lambda d: fk.variable(d, static_bold={"widths": {0x41: 620}}),
    # installation
    "file.readable": lambda d: (one(d), _cut(d, 100))[1],
    "sfnt.header": lambda d: (one(d), _patch_header(d))[1],
    "sfnt.required_tables": lambda d: one(d, mutate=_drop("OS/2")),
    "sfnt.outline_match": lambda d: one(d, mutate=_maxp_cff),
    "head.sane": lambda d: one(d, mutate=_bad_magic),
    "maxp.counts": lambda d: _patch(one(d), "maxp", 4, b"\x03\xe7"),
    "cmap.usable": lambda d: one(d, mutate=_no_windows_cmap),
    "sfnt.checksums": lambda d: _patch(one(d), "name", 0, b"\xff"),
    "os2.fstype": lambda d: one(d, os2={"fsType": 2}),
    # sources
    "source.files": lambda d: source(d, files={"glyphs/0005.glif": None, "glyphs/spare.glif": b"<glyph/>"}),
    "source.font_info": lambda d: source(d, info={"familyName": None, "descender": 200}),
    "source.features": lambda d: source(d, fea="feature ss01 { sub uni0041 by uni0041.ss01 } ss01;"),
    "source.components": lambda d: source(d, change=lambda gs: gs["uni00C1"]["components"].append(("gone", {}))),
    "source.unicodes": lambda d: source(d, change=lambda gs: gs["uni0042"]["unicodes"].append(0x41)),
    "source.kerning": lambda d: source(d, groups={"public.kern1.O": ["uni004F"], "public.kern1.Q": ["uni004F", "uni0051"]}, kerning={"public.kern1.O": {"uni0056": -9}}),
    "source.anchors": lambda d: source(d, change=lambda gs: gs["uni0301"].update(anchors=[("_above", 0, 700)])),
    "source.open_contours": lambda d: source(d, change=lambda gs: gs["uni0042"].update(contours=[[(50, 0, "move"), (550, 0, "line"), (550, 700, "line")]])),
    "source.fractional": lambda d: source(d, change=lambda gs: gs["uni0042"].update(width=600.5)),
    "source.designspace": lambda d: uk.project(d, default=500),
    "source.masters": lambda d: uk.project(d, bold={"change": lambda gs: gs["uni0042"]["contours"][0].insert(1, (300, 0, "line"))}),
    "source.interpolation": lambda d: uk.project(d, **swapped_dots()),
    # release
    "release.formats": lambda d: fk.family(d, web=False),
    "release.file_names": lambda d: one(d, "Wrong Name.ttf"),
    "release.passport": lambda d: one(d, names={"copyright": None}),
    "release.version": lambda d: one(d, version=0.5),
    "release.font_json": lambda d: (one(d), {"font_json": {"facts": {"styles": [
        {"postscript": "TestSans-Regular", "glyphs": 1, "unicodes": 1}]}}})[1],
}


# ------------------------------------------------------------------ tests

def source(folder, **kw):
    uk.ufo(os.path.join(folder, "TestSource-Regular.ufo"), **kw)


def swapped_dots():
    """Two dots that change places between the masters."""
    left, right = uk.rect(50, 0, 200, 150), uk.rect(400, 0, 550, 150)
    return dict(regular={"change": lambda gs: gs["uni0042"].update(contours=[left, right])},
                bold={"change": lambda gs: gs["uni0042"].update(contours=[right, left])})


def test_every_check_has_a_case():
    ids = {c.id for c in load_all()}
    assert ids == set(CASES), f"no case: {sorted(ids - set(CASES))}; no such check: {sorted(set(CASES) - ids)}"


@pytest.mark.parametrize("check_id", sorted(CASES))
def test_check_fires(check_id, tmp_path):
    ctx = CASES[check_id](tmp_path)
    ctx = dict(ctx) if isinstance(ctx, dict) else {}
    expect = ctx.pop("expect", None)
    result = inspect(tmp_path, only=[check_id], **ctx)
    assert not result["errors"], result["errors"]
    found = [i for i in result["issues"] if i["check"] == check_id]
    assert found, f"{check_id} did not fire"
    if expect:
        assert any(expect in i["summary"] for i in found), [i["summary"] for i in found]


@pytest.fixture(scope="module")
def clean(tmp_path_factory):
    folder = tmp_path_factory.mktemp("clean")
    fk.family(folder, styles=THREE, fea=kerned(TV), mutate=add_legacy_kern)  # TrueType, Desktop + Web, three styles to compare
    fk.family(folder, name="Test Serif", ext=".otf", chars=W + RUSSIAN)  # CFF, with letters two scripts share
    features_font(folder)                               # features, marks, kerning
    fk.build(os.path.join(folder, "Web", "TestFeat-Regular.woff2"), family="Test Feat", chars=W + [0x301],
             widths={0x301: 0}, extra_glyphs=DIGITS_TF, fea=FEA_CLEAN, mutate=add_legacy_kern,
             flavor="woff2", post_names=False)
    fk.variable(folder)                                 # variable font with its statics
    uk.project(folder)                                  # sources: a designspace with two masters
    return folder


# Harmless by definition and unavoidable in a font built by fontTools: HVAR has no side-bearing maps.
# The language hint is true of any Latin font that is not complete (here: Windows-1252 lacks ő ű).
ALLOWED_ON_CLEAN = {("charset.nearly_complete", "sets short of a few characters"),  # Windows-1252 is almost Adobe Latin 1
                    ("names.full_name_matches", "full name differs in case, spacing or Regular"),
                    ("vf.var_tables", "HVAR without side-bearing maps"),
                    ("charset.languages_almost", "languages one step away")}
NEED_INPUT = {"external.fontbakery", "release.font_json", "charset.languages_almost", "charset.required"}


def test_clean_set_is_silent(clean):
    result = inspect(clean)
    assert not result["errors"], result["errors"]
    issues = {(i["check"], i["key"].split("|", 1)[1]) for i in result["issues"]}
    assert issues <= ALLOWED_ON_CLEAN, sorted(issues - ALLOWED_ON_CLEAN)


def test_clean_set_exercises_every_check(clean):
    """A check that never applies to the clean set proves nothing by staying silent."""
    result = inspect(clean)
    idle = {c["id"] for c in result["checks"] if not c["files_passed"]} - NEED_INPUT - {"vf.var_tables"}
    assert not idle, f"never passed on the clean set: {sorted(idle)}"


def test_designer_level_runs_the_drawing_checks(clean):
    from core.checks import DESIGNER
    result = inspect(clean, level="designer")
    assert {c["id"] for c in result["checks"]} == set(DESIGNER)
    assert result["menus"] is None


def test_rule_cards_agree_with_the_code():
    from core import rules
    errors, _ = rules.validate(rules.load(), load_all())
    assert not errors, errors


def test_changelog_names_the_current_version():
    from core import VERSION
    with open(os.path.join(HERE, "..", "CHANGELOG.md"), encoding="utf-8") as fh:
        first = next(line for line in fh if line.startswith("## "))
    assert first.startswith(f"## {VERSION} "), f"CHANGELOG starts with {first.strip()!r}, the core is {VERSION}"


def test_readme_counts_the_checks():
    from core.checks import DESIGNER
    with open(os.path.join(HERE, "..", "README.md"), encoding="utf-8") as fh:
        text = fh.read()
    every, sources = len(load_all()), sum(c.id.startswith("source.") for c in load_all())
    for said in (f"There are {every} checks: {every - sources} for built fonts, {sources} for sources only", f"({len(DESIGNER)} checks)", f"(all {every} checks)"):
        assert said in text, said


def test_summary_separates_flagged_from_passed(tmp_path):
    """Every check of a category is exactly one of: flagged, passed, not performed or not applicable."""
    fk.family(tmp_path)
    fk.build(os.path.join(tmp_path, "Desktop", "Broken-Regular.ttf"), family="Broken Sans With A Very Long Family Name",
             widths={0xA0: 400}, os2={"fsSelection": 0x40})
    result = inspect(tmp_path)
    summary = result["summary"]
    titles = {c["id"]: c["title"] for c in result["checks"]}
    skipped = set(summary["not_performed"]) | set(summary["not_applicable"])
    for cat, row in summary["by_category"].items():
        flagged = {x["title"] for x in row["flagged"]}
        passed = set(row["passed"])
        assert not flagged & passed, (cat, flagged & passed)
        in_cat = {t for c, t in titles.items() if next(k for k in result["checks"] if k["id"] == c)["category"] == cat}
        assert flagged | passed | (in_cat & skipped) == in_cat, (cat, in_cat - flagged - passed - skipped)
    flagged_ids = {x["check"] for row in summary["by_category"].values() for x in row["flagged"]}
    assert flagged_ids == {i["check"] for i in result["issues"]}
    for row in summary["by_category"].values():
        for x in row["flagged"]:
            assert all(i in {p["id"] for p in result["issues"]} for i in x["issues"])


def test_presets_select_the_expected_checks(tmp_path):
    from core.checks import PRESETS, DESIGNER
    fk.family(tmp_path)
    for level in ("designer", "engineer"):
        full = inspect(tmp_path, level=level)
        assert full["scope"]["partial"] is False and full["scope"]["run"] == full["scope"]["available"]
        for name, pr in PRESETS.items():
            if name == "all":
                continue
            paths = inventory.collect([str(tmp_path)])
            try:
                result = run(paths, level=level, preset=name, ots={rel: "ok" for _, rel in paths})
            except ValueError:
                # a preset can be empty at the designer level (e.g. names): that is an error, not a silent full run
                assert not [c for c in load_all() if any(c.id.startswith(x) for x in pr["prefixes"]) and
                            (level == "engineer" or c.id in DESIGNER)]
                continue
            ran = {c["id"] for c in result["checks"]}
            want = {c.id for c in load_all() if any(c.id.startswith(x) for x in pr["prefixes"]) and
                    (level == "engineer" or c.id in DESIGNER)}
            assert ran == want, (level, name)
            assert result["scope"]["preset"] == name
            assert result["scope"]["partial"] == (len(want) < result["scope"]["available"])


def test_partial_run_is_marked_everywhere(tmp_path):
    from core.report_html import render
    from core.report_xlsx import render as render_xlsx
    fk.family(tmp_path)
    paths = inventory.collect([str(tmp_path)])
    result = run(paths, preset="differences", ots={rel: "ok" for _, rel in paths})
    assert result["scope"]["run"] == 16 and result["scope"]["partial"]
    assert f"Partial run: 16 of {len(load_all())} checks" in render(result)
    assert render_xlsx(result)[:2] == b"PK"


def test_unknown_preset_and_conflicts_fail_loudly(tmp_path):
    fk.family(tmp_path)
    paths = inventory.collect([str(tmp_path)])
    with pytest.raises(ValueError):
        run(paths, preset="nope")
    with pytest.raises(ValueError):
        run(paths, preset="names", only=["vf."])
    with pytest.raises(ValueError):
        run(paths, only=["no.such.check"])


def test_partial_run_reports_no_symptoms_of_checks_that_did_not_run(tmp_path):
    fk.family(tmp_path)
    fk.build(os.path.join(tmp_path, "Desktop", "Broken-Regular.ttf"), family="Broken Sans With A Very Long Family Name")
    paths = inventory.collect([str(tmp_path)])
    ots = {rel: "ok" for _, rel in paths}
    full = run(paths, ots=ots)
    assert any(s["check"] == "names.gdi_length" for s in full["symptoms"]), "the clean case for this test is gone"
    partial = run(paths, ots=ots, preset="differences")
    assert partial["issues"] == [] and partial["symptoms"] == []
    only_gdi = run(paths, ots=ots, only=["names.gdi_length"])
    assert {s["check"] for s in only_gdi["symptoms"]} == {"names.gdi_length"}
    assert all(s["parent"] != "—" for s in only_gdi["symptoms"])


def test_check_order_does_not_depend_on_import_order():
    ids = [c.id for c in load_all()]
    assert ids == sorted(ids, key=lambda i: (next(c.category for c in load_all() if c.id == i), i))


# ------------------------------------------------------------------ languages (CLDR)

def test_languages_supported_almost_and_out_of_reach():
    from core import languages as lg
    polish = set(map(ord, "aąbcćdeęfghijklłmnńoóprsśtuwyzźż" + "AĄBCĆDEĘFGHIJKLŁMNŃOÓPRSŚTUWYZŹŻ"))
    full = lg.coverage(polish)
    assert "pl" in {x["tag"] for x in full["supported"]}
    short = lg.coverage(polish - {ord("ł"), ord("Ł")})
    assert "pl" not in {x["tag"] for x in short["supported"]}
    near = {a["lang"]["tag"]: a for a in short["almost"]}
    assert near["pl"]["letters"] == 1 and set(near["pl"]["missing"]) == {"ł", "Ł"}
    far = lg.coverage(set(range(0x20, 0x7F)))
    assert "pl" not in {x["tag"] for x in far["supported"]} | {a["lang"]["tag"] for a in far["almost"]}, "eight letters missing"
    assert "en" in {x["tag"] for x in far["supported"]}


def test_a_composed_letter_counts_only_with_a_mark_feature():
    from core import languages as lg
    base = set(range(0x20, 0x7F)) | {0x301}  # ASCII and a combining acute
    without = {a["lang"]["tag"] for a in lg.coverage(base, compose=False)["almost"]}
    with_mark = lg.coverage(base | {0x300, 0x302, 0x303, 0x308, 0x327, 0x30C, 0x30A}, compose=True)
    assert "es" not in {x["tag"] for x in lg.coverage(base, compose=False)["supported"]}
    assert "es" in {x["tag"] for x in with_mark["supported"]} | {a["lang"]["tag"] for a in with_mark["almost"]}


def test_compact_encoding_round_trips():
    from core import languages as lg
    units = ["a", "b", "c", "d", "e", "ß", "{x}", "\u0301", " ", "ab", "가", "각", "갂", "갃", "간", "\\"]
    assert lg.decode_units(lg.encode_units(units)) == units


def test_cldr_unicode_set_parser():
    sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
    from build_languages import parse_unicode_set
    assert parse_unicode_set("[a ą b-d {ae} \\u0301 é]") == ["a", "ą", "b", "c", "d", "ae", "\u0301", "é"]
    assert parse_unicode_set("[ぁァあア ー]") == list("ぁァあア") + ["ー"]


def test_language_data_is_shipped_with_its_licence():
    from core import languages as lg
    db = lg.database()
    assert "CLDR" in db["source"] and len(db["languages"]) > 200
    with open(os.path.join(HERE, "..", "core", "data", "LICENSE-CLDR.txt"), encoding="utf-8") as fh:
        assert "UNICODE LICENSE" in fh.read().upper()


def test_languages_section_is_in_the_report_and_the_workbook(tmp_path):
    from core.report_html import render
    from core.report_xlsx import render as render_xlsx
    import io, openpyxl
    fk.family(tmp_path)
    result = inspect(tmp_path)
    langs = result["languages"]
    assert langs["groups"] and all(t in langs["names"] for g in langs["groups"] for t in g["supported"])
    assert len(langs["groups"]) == 1, "Regular and Bold (and their web copies) cover the same languages"
    page = render(result)
    assert "<h2>Coverage</h2>" in page and "data-pane='langs'" in page and "id='languages'" in page
    wb = openpyxl.load_workbook(io.BytesIO(render_xlsx(result)))
    assert "Languages" in wb.sheetnames
    statuses = {row[4] for row in wb["Languages"].iter_rows(min_row=2, values_only=True)}
    assert {"supported", "one step away"} <= statuses


def test_partial_coverage_lists_what_to_add():
    from core import languages as lg
    cmap = set(fk.western())
    result = lg.coverage(cmap)
    hungarian = next(a for a in result["partial"] if a["lang"]["tag"] == "hu")
    assert hungarian["need"] == [0x150, 0x151, 0x170, 0x171] and hungarian["total"] - hungarian["letters"] > 20
    assert all((a["total"] - a["letters"]) / a["total"] >= lg.PARTIAL_MIN_SHARE for a in result["partial"])
    assert {a["lang"]["tag"] for a in result["almost"]} <= {a["lang"]["tag"] for a in result["partial"]}
    # a language the font has nothing of is not listed at all
    assert "ko" not in {a["lang"]["tag"] for a in result["partial"]}


def test_language_data_has_regions_and_letter_counts(tmp_path):
    from core import languages as lg
    assert {"EU", "AS", "AM", "AF", "OC"} >= {r for x in lg.database()["languages"] for r in x["regions"]}
    assert all(x["regions"] for x in lg.database()["languages"])
    fk.family(tmp_path)
    langs = inspect(tmp_path)["languages"]
    assert "EU" in langs["names"]["en"]["regions"] and langs["names"]["en"]["letters"] >= 26


def test_report_languages_are_rows_with_filters_and_copyable_letters(tmp_path):
    import re
    from core.report_html import render
    fk.family(tmp_path)
    html = render(inspect(tmp_path))
    row = re.search(r"<div class='lrow [a-z]+' data-name=\"hungarian\".*?</div></div>", html, re.S)
    assert row, "Hungarian is 4 letters short of a Windows-1252 font and gets a row"
    text = row.group(0)
    assert 'data-chars="ŐőŰű"' in text and 'data-names="Ohungarumlaut ohungarumlaut Uhungarumlaut uhungarumlaut"' in text
    assert "Ohungarumlaut" in text and "LATIN CAPITAL LETTER O WITH DOUBLE ACUTE" in text
    assert "data-f='region:EU'" in html and "data-f='status:near'" in html and "data-union='names'" in html
    # a supported language shows its real letter count, not 1/1
    english = re.search(r"data-name=\"english\".*?<div class='lp'>(.*?)</div>", html, re.S).group(1)
    assert "100.0 %" in english and "(26/26)" in english


def test_workbook_languages_sheet_has_percent_and_code_points(tmp_path):
    import io, openpyxl
    from core.report_xlsx import render as render_xlsx
    fk.family(tmp_path)
    wb = openpyxl.load_workbook(io.BytesIO(render_xlsx(inspect(tmp_path))))
    rows = list(wb["Languages"].iter_rows(min_row=1, values_only=True))
    assert rows[0][5] == "Letters covered, %" and rows[0][6] == "Code points to add"
    hu = next(r for r in rows[1:] if r[1] == "Hungarian")
    assert hu[4] in ("one step away", "partial") and "U+0151" in hu[6] and 80 < hu[5] < 100


# ------------------------------------------------------------------ character sets

def test_charset_encoding_round_trips():
    from core import charsets as cs
    cps = {0x20, 0x21, 0x22, 0x41, 0x20AC, 0x1F600, 0x1F601}
    assert cs.decode(cs.encode(cps)) == cps
    assert cs.expand(cs.ranges(sorted(cps))) == sorted(cps)
    assert cs.ranges([1, 2, 3, 9]) == [[1, 3], [9, 9]]


def test_charsets_cover_the_known_sets_and_keep_the_store_minimum():
    from core import charsets as cs
    db = cs.database()
    assert len(db["sets"]) >= 25 and set(db["sets"]) == set(db["meta"])
    assert len(db["sets"]["Western European (cp1252)"]) == 218 and len(db["sets"]["ASCII"]) == 95
    assert db["sets"]["Latin 1 (ISO 8859-1)"] <= db["sets"]["Western European (cp1252)"]
    assert {m["script"] for m in db["meta"].values()} >= {"Latn", "Cyrl", "Grek", "Arab", "Hebr"}
    with open(os.path.join(HERE, "..", "core", "data", "LICENSE-GLYPHSETS.txt"), encoding="utf-8") as fh:
        assert "Apache License" in fh.read()


def test_charset_coverage_counts_and_lists_what_is_missing():
    from core import charsets as cs
    cov = cs.coverage(set(fk.western()))
    assert cov["Western European (cp1252)"] == {"have": 218, "total": 218, "missing": []}
    assert cov["ASCII"]["missing"] == [] and cov["Latin 1 (ISO 8859-1)"]["missing"] == []
    hu = cov["Central European (cp1250)"]
    assert hu["have"] < hu["total"] and 0x151 in hu["missing"] and 0x20AC not in hu["missing"]
    cyr = cov["Cyrillic (cp1251)"]
    assert cyr["have"] < 0.6 * cyr["total"]  # ASCII and shared punctuation only, no Cyrillic letters
    # a project's own set joins the list
    mine = cs.coverage({1, 2}, extra={"Mine": {1, 2, 3}})["Mine"]
    assert mine == {"have": 2, "total": 3, "missing": [3]}


def test_result_charsets_groups_and_stores_missing_as_ranges(tmp_path):
    from core import charsets as cs
    fk.family(tmp_path)
    cset = inspect(tmp_path)["charsets"]
    assert len(cset["groups"]) == 1, "Regular, Bold and their web copies cover the same sets"
    g = cset["groups"][0]
    assert set(g["have"]) == set(cset["sets"])
    assert g["have"]["Western European (cp1252)"] == 218 and "Western European (cp1252)" not in g["missing"]
    assert g["missing"]["Central European (cp1250)"] and all(len(r) == 2 for r in g["missing"]["Central European (cp1250)"])
    total = cset["sets"]["Central European (cp1250)"]["total"]
    assert g["have"]["Central European (cp1250)"] + len(cs.expand(g["missing"]["Central European (cp1250)"])) == total


def test_report_character_sets_are_rows_with_copyable_code_points(tmp_path):
    import re
    from core.report_html import render
    fk.family(tmp_path)
    page = render(inspect(tmp_path))
    row = re.search(r"<div class='lrow [a-z]+' data-name=\"central european \(cp1250\)\".*?</div></div>", page, re.S)
    assert row, "cp1250 is partly covered by a Windows-1252 font and gets a row"
    text = row.group(0)
    assert "U+0151" in text and "ohungarumlaut" in text and "ő" in text
    assert "data-f='group:Windows'" in page and "data-f='script:Cyrl'" in page and "data-f='sort:size'" in page
    ascii_row = re.search(r"data-name=\"ascii\".*?<div class='lp'>(.*?)</div>", page, re.S).group(1)
    assert "100.0 %" in ascii_row and "(95/95)" in ascii_row


def test_workbook_coverage_sheet_lists_every_set(tmp_path):
    import io, openpyxl
    from core.report_xlsx import render as render_xlsx
    fk.family(tmp_path)
    result = inspect(tmp_path)
    rows = list(openpyxl.load_workbook(io.BytesIO(render_xlsx(result)))["Coverage"].iter_rows(min_row=1, values_only=True))
    assert rows[0][1] == "Character set" and rows[0][7] == "Code points to add"
    assert {r[1] for r in rows[1:]} == set(result["charsets"]["sets"])
    cp1250 = next(r for r in rows[1:] if r[1] == "Central European (cp1250)")
    assert cp1250[6] < 100 and "U+0151" in cp1250[7]


# ------------------------------------------------------------------ start-up: bundle, stages, site

def test_bundle_holds_the_core_and_the_cards_and_its_hash_follows_them(tmp_path):
    import shutil
    sys.path.insert(0, os.path.join(HERE, ".."))
    import bundle
    b = bundle.make()
    assert "__init__.py" in b["core"] and "checks/names.py" in b["core"] and "data/languages.json" in b["core"]
    assert "names.gdi_length.md" in b["rules"] and not any("__pycache__" in k for k in b["core"])
    assert bundle.make()["hash"] == b["hash"]
    # a copy with one word changed has another hash
    shutil.copytree(os.path.join(HERE, "..", "core"), tmp_path / "core", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(HERE, "..", "rules"), tmp_path / "rules")
    assert bundle.make(str(tmp_path))["hash"] == b["hash"]
    (tmp_path / "rules" / "names.gdi_length.md").write_text(b["rules"]["names.gdi_length.md"] + "\nedited\n")
    assert bundle.make(str(tmp_path))["hash"] != b["hash"]


def test_run_tells_its_stages(tmp_path):
    fk.family(tmp_path)
    paths = inventory.collect([str(tmp_path)])
    seen = []
    run(paths, ots={rel: "ok" for _, rel in paths}, stage=seen.append)
    assert seen == ["family and package checks", "collecting findings", "drawing the findings", "menu simulation", "character sets and languages"]
    seen.clear()
    run(paths, level="designer", ots={rel: "ok" for _, rel in paths}, stage=seen.append)
    assert "menu simulation" not in seen and seen[-1] == "character sets and languages"


def test_built_site_loads_in_one_request_and_has_what_the_page_installs(tmp_path):
    import json
    sys.path.insert(0, os.path.join(HERE, ".."))
    import build_site
    build_site.main(str(tmp_path))
    data = json.load(open(tmp_path / "core.bundle.json", encoding="utf-8"))
    sw = (tmp_path / "sw.js").read_text()
    assert f'VERSION = "{data["hash"]}"' in sw and "__VERSION__" not in sw
    assert not (tmp_path / "web" / "sw.js").exists(), "the worker script belongs at the site root, where its scope is the whole site"
    wheels = json.load(open(tmp_path / "wheels.json"))
    assert set(wheels) == {"openpyxl", "munkres"}
    assert all((tmp_path / "wheels" / f).exists() for names in wheels.values() for f in names)
    assert (tmp_path / "wheels" / wheels["munkres"][0]).stat().st_size > 1000


def test_spacing_accents_marked_in_gdef_keep_their_width(tmp_path):
    """breve, caron… are GDEF marks in many sources but are typed alone: not a combining mark."""
    def gdef_marks(font):
        from fontTools.ttLib import newTable
        from fontTools import ttLib
        from fontTools.ttLib.tables import otTables as ot
        cmap = font.getBestCmap()
        gdef = newTable("GDEF")
        gdef.table = ot.GDEF()
        gdef.table.Version = 1.0
        gdef.table.GlyphClassDef = ot.GlyphClassDef()
        gdef.table.GlyphClassDef.classDefs = {cmap[0x2D8]: 3, cmap[0x301]: 3}
        for n in ("AttachList", "LigCaretList", "MarkAttachClassDef"):
            setattr(gdef.table, n, None)
        font["GDEF"] = gdef
    features_font(tmp_path, chars=W + [0x301, 0x2D8], widths={0x301: 0, 0x2D8: 327}, mutate=gdef_marks)
    assert not [i for i in inspect(tmp_path, only=["glyphs.mark_widths"])["issues"] if i["check"] == "glyphs.mark_widths"]


def test_a_file_the_font_library_cannot_open_is_reported(tmp_path):
    """A cut-off file used to vanish from the report: every check was 'not applicable' to it."""
    path = one(tmp_path)
    raw = open(path, "rb").read()
    open(path, "wb").write(raw[:-200])
    found = {i["check"] for i in inspect(tmp_path)["issues"]}
    assert "sfnt.header" in found


def test_install_preset_is_silent_on_a_good_font_and_loud_on_a_broken_one(tmp_path):
    from core.checks import PRESETS
    good = tmp_path / "good"
    one(good)
    assert not inspect(good, preset="install")["issues"]
    bad = tmp_path / "bad"
    _patch(one(bad), "maxp", 4, b"\x03\xe7")
    found = {i["check"] for i in inspect(bad, preset="install")["issues"]}
    assert "maxp.counts" in found
    assert "install" in PRESETS


def test_issue_carries_a_tracker_line_and_passed_checks_say_what_was_measured(tmp_path):
    one(tmp_path, widths={0xA0: 400})
    result = inspect(tmp_path)
    issue = next(i for i in result["issues"] if i["check"] == "glyphs.spaces")
    assert issue["tracker"].startswith(f"[{issue['id']} / ") and issue["fix"] in issue["tracker"]
    measured = {c["id"]: c.get("measured") for c in result["checks"]}
    assert "glyphs per font" in measured["maxp.counts"] and measured["sfnt.header"]
    detail = [x for row in result["summary"]["by_category"].values() for x in row["passed_detail"]]
    assert any(x["check"] == "maxp.counts" and x["measured"] for x in detail)


def test_known_behaviour_and_what_is_not_verified_are_listed(tmp_path):
    fk.variable(tmp_path)
    result = inspect(tmp_path)
    assert result["not_verified"] and any("menus.html" in t for t in result["not_verified"])
    ids = [x["id"] for x in result["external"]]
    assert ids == [f"E-{n:02d}" for n in range(1, len(ids) + 1)]
    assert any("twice" in x["title"] for x in result["external"])


@pytest.mark.parametrize("level", ["designer", "engineer"])
@pytest.mark.parametrize("content,says", [
    (None, "cannot be read as a font"), (b"", "an empty file"), (b"<!DOCTYPE html><html>404</html>", "a web page"),
    (b"PK\x03\x04 archive", "a ZIP archive"), (b"\x00\x01\x00\x00", "cannot be read as a font")])
def test_an_unreadable_file_is_named_at_both_levels(tmp_path, level, content, says):
    path = one(tmp_path)
    if content is None:
        _cut(tmp_path, -200)
    else:
        open(path, "wb").write(content)
    found = [i for i in inspect(tmp_path, level=level)["issues"] if i["check"] == "file.readable"]
    assert found and says in found[0]["summary"], [i["summary"] for i in found]


def test_a_counter_close_to_its_letter_is_not_an_outer_contour(tmp_path):
    good, bad = tmp_path / "good", tmp_path / "bad"
    one(good, shapes={0x30: _quad_ring})
    one(bad, shapes={0x30: lambda pen: _quad_ring(pen, reverse_outer=True)})
    assert not inspect(good, only=["outline.direction"])["issues"]
    [issue] = inspect(bad, only=["outline.direction"])["issues"]
    assert any("U+0030" in g for g in issue["glyphs"])


def test_fast_and_exact_contour_direction_agree(tmp_path):
    from core.checks import outline as o
    from core.fontview import FontView
    path = one(tmp_path, shapes={0x30: _quad_ring, 0x4F: _counterclockwise, 0x51: lambda pen: _quad_ring(pen, True)})
    view = FontView(path, inventory.facts_for([(path, "a.ttf")])[0])
    glyf = view.font["glyf"]
    answers = {n: (o._wrong_direction_glyf(glyf, n), o._wrong_direction(view, n)) for n in view.glyph_order}
    assert all(a == b for a, b in answers.values()), {n: x for n, x in answers.items() if x[0] != x[1]}
    assert answers["uni004F"][0] and answers["uni0051"][0] and not answers["uni0030"][0]


def test_characters_that_are_blank_by_definition_may_be_empty(tmp_path):
    blank = {0x2800, 0x034F, 0xFE0F, 0x3164}
    one(tmp_path, chars=W + sorted(blank), empty=blank, widths={0x034F: 0, 0xFE0F: 0})
    assert not inspect(tmp_path, only=["glyphs.empty_mapped"])["issues"]


def kern_font(folder, *subtables):
    first = "".join(x + "\n" for x in subtables if isinstance(x, str))
    subtables = [x for x in subtables if not isinstance(x, str)]
    rules = first + "\n  subtable;\n".join("\n".join(f"  pos [{a}] [{b}] {v};" for a, b, v in pairs) for pairs in subtables)
    return one(folder, mutate=add_legacy_kern, fea=LANGS + "feature kern {\n" + rules + "\n} kern;\n")


A, T, V_, Y = "uni0041", "uni0054", "uni0056", "uni0059"


@pytest.mark.parametrize("what,subtables,hidden", [
    # A is covered by the first subtable, T and Y have no class there: Chrome and CoreText stop at it (measured)
    ("no class for the second glyph", ([(f"{A} {V_}", f"{A} {V_}", -50)], [(f"{A} {T}", f"{T} {Y}", -30)]), 2),
    # T has a class in the first subtable (after V), so A + T gets its empty value
    ("an empty value answers first", ([(A, A, -50), (V_, T, -20)], [(A, T, -30)]), 1),
    ("the same value answers first", ([(A, T, -30)], [(A, f"{T} {Y}", -30)]), 1),   # only A + Y is lost
    # a list of single pairs at the start answers first: a real variable font keeps & + Cyrillic kerned this way
    ("a pair list named it before", ([(f"{A} {V_}", f"{A} {V_}", -50)], [(f"{A} {T}", f"{T} {Y}", -30)], f"  pos {A} {T} -30;\n  pos {A} {Y} -30;"), 0),
    ("the pair list says another value", ([(f"{A} {V_}", f"{A} {V_}", -50)], [(f"{A} {T}", f"{T} {Y}", -30)], f"  pos {A} {T} -10;\n  pos {A} {Y} -30;"), 1),
    ("no shared first glyph", ([(A, T, -30)], [(V_, T, -30)]), 0),
])
def test_hidden_kerning_pairs(tmp_path, what, subtables, hidden):
    kern_font(tmp_path, *subtables)
    issues = inspect(tmp_path, only=["layout.kern_shadowed"])["issues"]
    assert [i["measured"].split()[0] for i in issues] == ([str(hidden)] if hidden else []), [i["measured"] for i in issues]
    assert all(i["action"] == "fix" for i in issues)
