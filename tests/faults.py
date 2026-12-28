#!/usr/bin/env python3
"""How many defects are noticed: a sound family is damaged in one place at a time and inspected after each.

    python tests/faults.py                                the drawn families of tests/sketch.py
    python tests/faults.py Acme-*.ttf --style Bold        a static TrueType family of your own, damaged in one style
    python tests/faults.py AcmeVF.ttf                     a variable font
        [--only drawing,kerning] [--json out.json]

The fonts are only read; damaged copies go to a temporary folder and are deleted. A defect is noticed when the damaged family
gets a finding that asks for something (Fix or Confirm) which the sound family does not get. What cannot be planted (no kerning
for the pair, no small caps) is left out of the count.

corpus.py is the other half: how much the rules say about fonts that are fine.
"""

import argparse
import copy
import json
import os
import re
import sys
import tempfile
import time
from collections import Counter, namedtuple
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

from fontTools.pens.recordingPen import DecomposingRecordingPen  # noqa: E402
from fontTools.pens.ttGlyphPen import TTGlyphPen  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates  # noqa: E402

Fault = namedtuple("Fault", "id group title make notices missed")
FAULTS = []
DRAWING, SPACING, KERNING, TABLES, MARKS, VARIABLE = ("drawing", "spacing and characters", "kerning and features", "names and tables", "marks and ligatures", "variable fonts")


def fault(group, title, notices=None, missed=None):
    """Registers a defect. `notices`: the check that finds it; `missed`: why none does yet."""
    def register(make):
        FAULTS.append(Fault(make.__name__, group, title, make, notices, missed))
        return make
    return register


class Absent(LookupError):
    """The font has no place for this defect."""


class Family:
    """The fonts of a family, opened when needed; `f` is the one to damage."""

    def __init__(self, files, style):
        self.files = {os.path.basename(p): p for p in files}
        self.key = next((k for k in self.files if re.search(rf"\b{re.escape(style)}\b", re.sub(r"[-_.]", " ", k))), None) if style else next(iter(self.files))
        if not self.key:
            sys.exit(f"no file of the style {style}")
        self.open = {}

    def font(self, key):
        if key not in self.open:
            self.open[key] = TTFont(self.files[key])
        return self.open[key]

    @property
    def f(self):
        return self.font(self.key)

    @property
    def others(self):
        return [self.font(k) for k in self.files if k != self.key]

    @property
    def fonts(self):
        return [self.font(k) for k in self.files]

    def table(self, tag):
        if tag not in self.f:
            raise Absent(f"no {tag} table")
        return self.f[tag].table

    def n(self, ch, font=None):
        name = (font or self.f).getBestCmap().get(ord(ch))
        if name is None:
            raise Absent(f"no {ch}")
        return name

    def contours(self, ch, font=None):
        """(glyph name, [[(x, y, on the curve)]]) of a character, components drawn out."""
        font = font or self.f
        name, glyphs = self.n(ch, font), font.getGlyphSet()
        rec, pen = DecomposingRecordingPen(glyphs), TTGlyphPen(None)
        glyphs[name].draw(rec)
        rec.replay(pen)
        g = pen.glyph()
        out, start = [], 0
        for end in g.endPtsOfContours if g.numberOfContours else []:
            out.append([(*g.coordinates[i], g.flags[i] & 1) for i in range(start, end + 1)])
            start = end + 1
        return name, out

    def redraw(self, name, contours, width=None):
        g = Glyph()
        g.coordinates = GlyphCoordinates([(x, y) for c in contours for x, y, _ in c])
        g.flags = bytearray(int(on) for c in contours for _, _, on in c)
        g.endPtsOfContours, g.numberOfContours, k = [], len(contours), -1
        for c in contours:
            k += len(c)
            g.endPtsOfContours.append(k)
        from fontTools.ttLib.tables import ttProgram
        g.program = ttProgram.Program()
        g.program.fromBytecode(b"")
        g.recalcBounds(self.f["glyf"])
        glyf, hmtx = self.f["glyf"], self.f["hmtx"]
        glyf[name] = g
        hmtx[name] = (hmtx[name][0] if width is None else width, g.xMin)
        for other in self.f.getGlyphOrder():  # letters built of this one move with it, as an export would do
            if glyf[other].isComposite() and name in glyf[other].getComponentNames(glyf):
                glyf[other].recalcBounds(glyf)
                hmtx[other] = (hmtx[other][0], glyf[other].xMin)
        return name

    def change(self, ch, fn, width=0):
        """Redraws a character: fn gets its contours and returns the new ones."""
        name, cs = self.contours(ch)
        return self.redraw(name, fn(cs), self.f["hmtx"][name][0] + width)

    def widen(self, name, by=0, times=1):
        w, l = self.f["hmtx"][name]
        self.f["hmtx"][name] = (round(w * times + by), l)
        return name

    def rename(self, ident, text):
        found = [r for r in self.f["name"].names if r.nameID == ident]
        for r in found:
            r.string = text(r.toUnicode()) if callable(text) else text
        return found


def area(c):
    return sum(c[i][0] * c[(i + 1) % len(c)][1] - c[(i + 1) % len(c)][0] * c[i][1] for i in range(len(c))) / 2


def largest_first(cs):
    return sorted(cs, key=lambda c: -abs(area(c)))


def bottom_first(cs):
    return sorted(cs, key=lambda c: min(p[1] for p in c))


def shifted(c, dx=0, dy=0):
    return [(x + dx, y + dy, on) for x, y, on in c]


def left(cs):
    return min(p[0] for c in cs for p in c)


def moved(cs, test, dx=0, dy=0):
    return [[(x + dx, y + dy, on) if test(x, y) else (x, y, on) for x, y, on in c] for c in cs]


# ------------------------------------------------------------------ drawing

@fault(DRAWING, "a kink: a handle of s is turned off the tangent", missed="smoothness of curves is not checked yet: ten sound families of twenty have such places")
def kink(F):
    def turn(cs):
        for c in cs:
            for i, (x, y, on) in enumerate(c):
                p, q = c[i - 1], c[(i + 1) % len(c)]
                a, b = (x - p[0], y - p[1]), (q[0] - x, q[1] - y)
                if on and not p[2] and not q[2] and min(map(abs, (*a, *b))) > 4 and abs(a[0] * b[1] - a[1] * b[0]) < 0.05 * (abs(a[0]) + abs(a[1])) * (abs(b[0]) + abs(b[1])):
                    c[(i + 1) % len(c)] = (q[0] + 10, q[1] + 10, 0)
                    return cs
        raise Absent("no smooth node on a slope")
    return F.change("s", turn)


@fault(DRAWING, "a stem of H leans by 2 units", "outline.near_straight")
def almost_straight(F):
    def lean(cs):
        x0, top = left(cs), max(p[1] for c in cs for p in c)
        return moved(cs, lambda x, y: x == x0 and y == top, dx=2)
    return F.change("H", lean)


@fault(DRAWING, "the counter of o runs the wrong way and is black", "outline.filled")
def counter_direction(F):
    def turn(cs):
        cs = largest_first(cs)
        cs[1] = cs[1][::-1]
        return cs
    return F.change("o", turn)


@fault(DRAWING, "all contours of m run the wrong way", "outline.direction")
def reversed_glyph(F):
    return F.change("m", lambda cs: [c[::-1] for c in cs])


@fault(DRAWING, "a handle at the top of O is 24 units too high: the extreme is inside the curve", "outline.extrema")
def tilted_extreme(F):
    def tilt(cs):
        cs = largest_first(cs)
        top = max(p[1] for p in cs[0])
        i = next(i for i, p in enumerate(cs[0]) if p[1] == top and not p[2])
        cs[0][i] = (cs[0][i][0], top + 24, 0)
        return cs
    return F.change("O", tilt)


@fault(DRAWING, "o is 12 units lower than e and c", "outline.zones")
def no_overshoot(F):
    def flatten(cs):
        low, high = min(p[1] for c in cs for p in c), max(p[1] for c in cs for p in c)
        return [[(x, round(low + 12 + (y - low) * (high - low - 24) / (high - low)), on) for x, y, on in c] for c in cs]
    return F.change("o", flatten)


@fault(DRAWING, "ё has one dot", "glyphs.accents")
def dot_lost(F):
    return F.change("ё", lambda cs: bottom_first(cs)[:-1])


@fault(DRAWING, "the accent of é is 60 units off to the side", "glyphs.accents")
def accent_aside(F):
    def shift(cs):
        cs = bottom_first(cs)
        return cs[:-1] + [shifted(cs[-1], dx=60)]
    return F.change("é", shift)


@fault(DRAWING, "the dots of Ö sit on the letter", "outline.overlaps")
def accent_touches(F):
    def lower(cs):
        cs = bottom_first(cs)
        gap = min(p[1] for c in cs[-2:] for p in c) - max(p[1] for p in cs[0])
        return cs[:-2] + [shifted(c, dy=-gap - 60) for c in cs[-2:]]
    return F.change("Ö", lower)


@fault(DRAWING, "è is drawn with the accent of é", "glyphs.mixed_up")
def wrong_accent(F):
    return F.redraw(F.n("è"), F.contours("é")[1])


@fault(DRAWING, "a speck of 3 units in g", "outline.stray")
def speck(F):
    def add(cs):
        x, y, _ = cs[0][0]
        return cs + [[(x + 150, y + 900, 1), (x + 152, y + 903, 1), (x + 153, y + 900, 1)]]
    return F.change("g", add)


@fault(DRAWING, "the contour of H is there twice", "outline.stray")
def doubled(F):
    return F.change("H", lambda cs: cs + [list(cs[0])])


@fault(DRAWING, "ж is empty", "glyphs.empty_mapped")
def emptied(F):
    name = F.n("ж")
    F.f["glyf"][name] = Glyph()
    F.f["glyf"][name].numberOfContours = 0
    F.f["hmtx"][name] = (F.f["hmtx"][name][0], 0)
    return name


@fault(DRAWING, "@ still has the drawing of the Regular", "outline.other_style")
def not_emboldened(F):
    source = next((t for t in F.others if t["OS/2"].usWeightClass == 400), None)
    if source is None:
        raise Absent("no Regular")
    name, cs = F.contours("@", source)
    return F.redraw(F.n("@"), cs, source["hmtx"][name][0])


@fault(DRAWING, "a stem of И is 16 units thinner than those of Н", missed="stems are not measured yet: twelve sound families of twenty differ by as much")
def thin_stem(F):
    return F.change("И", lambda cs: moved(cs, lambda x, y, x0=left(cs): x == x0, dx=16))


@fault(DRAWING, "the outline of E crosses itself", "outline.overlaps")
def bow_tie(F):
    def swap(cs):
        cs[0][1], cs[0][2] = cs[0][2], cs[0][1]
        return cs
    return F.change("E", swap)


@fault(DRAWING, "a point of k flew 1500 units away", "metrics.win_clipping")
def flown(F):
    def fly(cs):
        x, y, on = cs[0][0]
        cs[0][0] = (x + 1500, y + 1500, on)
        return cs
    return F.change("k", fly)


@fault(DRAWING, "two points of p are one unit apart", missed="where overlaps were removed such points are common and do no harm")
def short_segment(F):
    def add(cs):
        x, y, _ = cs[0][0]
        cs[0].insert(1, (x + 1, y, 1))
        return cs
    return F.change("p", add)


@fault(DRAWING, "two points of p are in one place", "outline.zero_length")
def zero_segment(F):
    def add(cs):
        cs[0].insert(1, (*cs[0][0][:2], 1))
        return cs
    return F.change("p", add)


@fault(DRAWING, "Cyrillic А is a little narrower than Latin A", "glyphs.script_twins")
def lookalike(F):
    return F.change("А", lambda cs: [[(round(x * .98), y, on) for x, y, on in c] for c in cs], width=-12)


@fault(DRAWING, "( and ) stand at different heights", "glyphs.brackets")
def brackets(F):
    return F.change(")", lambda cs: [shifted(c, dy=30) for c in cs])


# ------------------------------------------------------------------ spacing and character set

@fault(SPACING, "d stands 40 units too far to the right", missed="side bearings of related letters are not compared yet")
def sidebearing(F):
    for _, anchors in anchors_of(F, "d"):  # in a source the anchors move with the letter
        for a in anchors:
            a.XCoordinate += 40
    return F.change("d", lambda cs: [shifted(c, dx=40) for c in cs], width=40)


@fault(SPACING, "и has no advance width", "glyphs.zero_width")
def no_width(F):
    return F.widen(F.n("и"), times=0)


@fault(SPACING, "4 is 8 units wider than the other figures", "glyphs.tabular")
def figure_width(F):
    if len({F.f["hmtx"][F.n(c)][0] for c in "0123456789"}) > 1:
        raise Absent("the figures are not tabular")
    return F.widen(F.n("4"), by=8)


@fault(SPACING, "the no-break space is twice as wide as the space", "glyphs.spaces")
def no_break_space(F):
    name = F.n("\u00a0")
    if name == F.n(" "):
        new = name + ".nb"
        F.f["glyf"][new], F.f["hmtx"][new] = copy.deepcopy(F.f["glyf"][name]), F.f["hmtx"][name]
        for t in F.f["cmap"].tables:
            if 0xA0 in t.cmap:
                t.cmap[0xA0] = new
        name = new
    return F.widen(name, times=2)


@fault(SPACING, "the space is three times too wide", "glyphs.spaces")
def wide_space(F):
    for name in {F.n(" "), F.n("\u00a0")}:
        F.widen(name, times=3)


@fault(SPACING, "= is 24 units wider than +", "glyphs.sign_widths")
def sign_width(F):
    if F.f["hmtx"][F.n("=")][0] != F.f["hmtx"][F.n("+")][0]:
        raise Absent("+ and = differ in the sound font")
    return F.widen(F.n("="), by=24)


def unmap(ch, *fonts):
    for f in fonts:
        for t in f["cmap"].tables:
            t.cmap.pop(ord(ch), None)


@fault(SPACING, "ё is missing in one style", "charset.family_same")
def missing_in_one(F):
    unmap("ё", F.f)


@fault(SPACING, "і is missing in every style: Ukrainian is lost for one letter", "charset.case_pairs")
def missing_in_all(F):
    F.n("і")
    unmap("і", *F.fonts)


@fault(SPACING, "Ё is there and ё is not, in every style", "charset.case_pairs")
def case_pair(F):
    F.n("ё")
    unmap("ё", *F.fonts)


@fault(SPACING, "€ is missing in every style", "charset.store_minimum")
def no_euro(F):
    F.n("€")
    unmap("€", *F.fonts)


@fault(SPACING, "ь and ъ have changed places", "glyphs.mixed_up")
def swapped_codes(F):
    a, b = F.n("ь"), F.n("ъ")
    for t in F.f["cmap"].tables:
        if t.isUnicode() and ord("ь") in t.cmap:
            t.cmap[ord("ь")], t.cmap[ord("ъ")] = b, a


@fault(SPACING, "the soft hyphen is a wide dash", missed="programs hide the soft hyphen or draw the hyphen; a visible glyph does little harm")
def soft_hyphen(F):
    for t in F.f["cmap"].tables:
        if t.isUnicode():
            t.cmap[0xAD] = F.n("—")


@fault(SPACING, "the side bearing of R in hmtx is not that of the outline", "glyphs.bearings")
def stored_bearing(F):
    name = F.n("R")
    w, l = F.f["hmtx"][name]
    F.f["hmtx"][name] = (w, l + 20)


# ------------------------------------------------------------------ kerning and features

def subtables(font, tag):
    for lookup in font[tag].table.LookupList.Lookup if tag in font else ():
        for st in lookup.SubTable:
            yield getattr(st, "ExtSubTable", st)


def kern(F, a, b, value):
    """Changes the value of a pair where it is first found, in GPOS and in the legacy table."""
    a, b = F.n(a), F.n(b)
    for t in F.f["kern"].kernTables if "kern" in F.f else ():
        if (a, b) in t.kernTable:
            t.kernTable[a, b] = value(t.kernTable[a, b])
    for st in subtables(F.f, "GPOS"):
        if type(st).__name__ != "PairPos" or a not in st.Coverage.glyphs:
            continue
        if st.Format == 1:
            found = [r.Value1 for r in st.PairSet[st.Coverage.glyphs.index(a)].PairValueRecord if r.SecondGlyph == b]
        else:
            found = [st.Class1Record[st.ClassDef1.classDefs.get(a, 0)].Class2Record[st.ClassDef2.classDefs.get(b, 0)].Value1]
        for v in found:
            if v is not None and getattr(v, "XAdvance", 0):
                v.XAdvance = value(v.XAdvance)
                return
    raise Absent(f"no kerning for {a} {b}")


@fault(KERNING, "A V is kerned apart: the minus is lost", "layout.kern_family")
def kern_sign(F):
    kern(F, "A", "V", abs)


@fault(KERNING, "T o is kerned ten times too much", "layout.kern_family")
def kern_huge(F):
    kern(F, "T", "o", lambda v: v * 10)


@fault(KERNING, "Т о (Cyrillic) is kerned in every style but one", "layout.kern_family")
def kern_lost(F):
    kern(F, "Т", "о", lambda v: 0)


@fault(KERNING, "one style has no kerning at all", "layout.kern_family")
def kern_gone(F):
    if "kern" in F.f:
        del F.f["kern"]
    for r in F.table("GPOS").FeatureList.FeatureRecord:
        if r.FeatureTag == "kern":
            r.Feature.LookupListIndex, r.Feature.LookupCount = [], 0


@fault(KERNING, "one style lacks a feature the others have", "layout.features_family")
def feature_missing(F):
    table = F.table("GSUB")
    tags = {r.FeatureTag for r in table.FeatureList.FeatureRecord}
    tag = next((t for t in ("case", "onum", "tnum", "sups", "frac", "ordn", "ss01") if t in tags), None)
    if not tag:
        raise Absent("no feature to take away")
    keep = [i for i, r in enumerate(table.FeatureList.FeatureRecord) if r.FeatureTag != tag]
    place = {old: new for new, old in enumerate(keep)}
    table.FeatureList.FeatureRecord = [table.FeatureList.FeatureRecord[i] for i in keep]
    table.FeatureList.FeatureCount = len(keep)
    for s in table.ScriptList.ScriptRecord:
        for system in [s.Script.DefaultLangSys, *(l.LangSys for l in s.Script.LangSysRecord)]:
            if system:
                system.FeatureIndex = [place[i] for i in system.FeatureIndex if i in place]
                system.FeatureCount = len(system.FeatureIndex)


def figures(F):
    """The substitutions of the first feature that has all ten figures."""
    table, digits = F.table("GSUB"), [F.n(c) for c in "0123456789"]
    for r in table.FeatureList.FeatureRecord:
        if r.FeatureTag in ("onum", "lnum", "tnum", "pnum", "sups", "numr", "dnom", "subs"):
            for i in r.Feature.LookupListIndex:
                for st in table.LookupList.Lookup[i].SubTable:
                    st = getattr(st, "ExtSubTable", st)
                    if hasattr(st, "mapping") and all(d in st.mapping for d in digits):
                        return st.mapping, digits
    raise Absent("no feature with ten figures")


@fault(KERNING, "in a figure feature 3 turns into 8", "layout.alternates")
def figure_mixed(F):
    m, digits = figures(F)
    m[digits[3]] = m[digits[8]]


@fault(KERNING, "a figure feature leaves out 7", "layout.alternates")
def figure_left_out(F):
    m, digits = figures(F)
    del m[digits[7]]


# ------------------------------------------------------------------ names and tables

@fault(TABLES, "the family name has a double space in one style", "names.spaces")
def double_space(F):
    if " " not in F.f["name"].getDebugName(1):
        raise Absent("the family name is one word")
    for i in (1, 16, 4):
        F.rename(i, lambda s: s.replace(" ", "  ", 1))


@fault(TABLES, "a space at the end of the family name", "names.spaces")
def trailing_space(F):
    for i in (1, 16):
        F.rename(i, lambda s: s + " ")


@fault(TABLES, "the PostScript name has a space", "names.postscript")
def postscript_space(F):
    F.rename(6, lambda s: s.replace("-", " ") if "-" in s else s + " A")


@fault(TABLES, "the Bold is not marked as bold", "names.ribbi")
def bold_bit(F):
    if not F.f["head"].macStyle & 1:
        raise Absent("not a Bold")
    F.f["OS/2"].fsSelection &= ~0x20
    F.f["head"].macStyle &= ~1


@fault(TABLES, "the Bold has the weight class of a Regular", "os2.weight_class")
def weight_class(F):
    F.f["OS/2"].usWeightClass = 400


@fault(TABLES, "the version in the name table and in head differ", "names.version")
def version(F):
    F.f["head"].fontRevision += 1.5


@fault(TABLES, "one style is an older version", "names.family_consistent")
def older_version(F):
    F.f["head"].fontRevision = max(0.5, F.f["head"].fontRevision - .5)
    F.rename(5, f"Version {F.f['head'].fontRevision:.3f}")


@fault(TABLES, "the copyright text differs in one style", "names.family_consistent")
def copyright_text(F):
    F.rename(0, "Copyright 2009 Somebody Else")


@fault(TABLES, "the line spacing of one style is larger", "metrics.family_vertical")
def ascender(F):
    F.f["hhea"].ascent += 80
    F.f["OS/2"].sTypoAscender += 80


@fault(TABLES, "the line gap differs between hhea and OS/2", "metrics.line_spacing")
def line_gap(F):
    F.f["hhea"].lineGap += 150


@fault(TABLES, "the Windows ascent is lower than the accented capitals", "metrics.win_clipping")
def win_ascent(F):
    F.f["OS/2"].usWinAscent = 760 * F.f["head"].unitsPerEm // 1000


@fault(TABLES, "the x-height in OS/2 is zero", "metrics.x_cap_height")
def x_height(F):
    F.f["OS/2"].sxHeight = 0


@fault(TABLES, "the underline has no thickness", "os2.decoration")
def underline(F):
    F.f["post"].underlineThickness = 0


@fault(TABLES, "the underline of one style sits elsewhere than in the family", missed="told as Harmless: programs place the line in each style on its own")
def underline_place(F):
    F.f["post"].underlinePosition -= 90


@fault(TABLES, "the strikeout has no thickness", "os2.decoration")
def strikeout(F):
    F.f["OS/2"].yStrikeoutSize = 0


@fault(TABLES, "superscripts have no size", "os2.decoration")
def superscript(F):
    F.f["OS/2"].ySuperscriptXSize = F.f["OS/2"].ySuperscriptYSize = 0


@fault(TABLES, "an upright style with an italic angle", "post.italic")
def italic_angle(F):
    F.f["post"].italicAngle = -12


@fault(TABLES, "the caret slopes in an upright style", "post.italic")
def caret(F):
    F.f["hhea"].caretSlopeRise, F.f["hhea"].caretSlopeRun = 1000, 200


@fault(TABLES, "a proportional font is marked as monospaced", "post.fixed_pitch")
def fixed_pitch(F):
    F.f["post"].isFixedPitch = 1


@fault(TABLES, "PANOSE says monospaced", "post.fixed_pitch")
def panose(F):
    F.f["OS/2"].panose.bFamilyType, F.f["OS/2"].panose.bProportion = 2, 9


@fault(TABLES, "the average width is twice the real one", "os2.average_width")
def average_width(F):
    F.f["OS/2"].xAvgCharWidth *= 2


@fault(TABLES, "the Cyrillic code page is not declared", "os2.codepage_ranges")
def code_page(F):
    if not F.f["OS/2"].ulCodePageRange1 & 4:
        raise Absent("the sound font does not declare it either")
    F.f["OS/2"].ulCodePageRange1 &= ~4


@fault(TABLES, "Cyrillic is not declared in the Unicode ranges", "os2.unicode_ranges")
def unicode_range(F):
    if not F.f["OS/2"].ulUnicodeRange1 & 1 << 9:
        raise Absent("the sound font does not declare it either")
    F.f["OS/2"].ulUnicodeRange1 &= ~(1 << 9)


@fault(TABLES, "embedding is forbidden", "os2.fstype")
def embedding(F):
    F.f["OS/2"].fsType = 2


@fault(TABLES, "one style has no hinting", "tables.family_same")
def hinting(F):
    found = [t for t in ("fpgm", "prep", "cvt ", "gasp") if t in F.f]
    if not found:
        raise Absent("the family is not hinted")
    from fontTools.ttLib.tables import ttProgram
    glyf = F.f["glyf"]
    for n in glyf.keys():
        glyf[n].expand(glyf) if hasattr(glyf[n], "data") else None
        if hasattr(glyf[n], "program"):
            glyf[n].program = ttProgram.Program()
            glyf[n].program.fromBytecode(b"")
    for tag in found:
        del F.f[tag]


@fault(TABLES, "a style lost its typographic family name", "os2.weight_class")
def typographic_names(F):
    font = next((t for t in F.fonts if (t["name"].getDebugName(17) or "Regular") not in ("Regular", "Italic", "Bold", "Bold Italic")), None)
    if font is None:
        raise Absent("no style beyond the four has name IDs 16 and 17")
    font["name"].names = [r for r in font["name"].names if r.nameID not in (16, 17)]


@fault(TABLES, "two styles have the same full and PostScript names", "names.unique")
def same_names(F):
    other = F.others[0]["name"]
    for i in (4, 6):
        F.rename(i, other.getDebugName(i))


@fault(TABLES, "units per em differ in one style", "tables.family_same")
def units(F):
    from fontTools.ttLib.scaleUpem import scale_upem
    scale_upem(F.f, F.f["head"].unitsPerEm * 2)


# ------------------------------------------------------------------ marks and ligatures

def attached(F, ch):
    """[(subtable, place in its base coverage)] of a letter that takes marks."""
    found = [(st, i) for (st, i), _ in anchors_of(F, ch)]
    if not found:
        raise Absent(f"{ch} has no anchors")
    return found


def anchors_of(F, ch):
    """[((subtable, place in its base coverage), its anchors)]; empty when the letter takes no marks."""
    name = F.n(ch)
    places = [(st, st.BaseCoverage.glyphs.index(name)) for st in subtables(F.f, "GPOS") if type(st).__name__ == "MarkBasePos" and name in st.BaseCoverage.glyphs]
    return [((st, i), list(filter(None, st.BaseArray.BaseRecord[i].BaseAnchor))) for st, i in places]


@fault(MARKS, "the anchor of e is 150 units too high: the mark flies off", "layout.anchors")
def anchor_high(F):
    attached(F, "e")
    for _, anchors in anchors_of(F, "e"):
        for a in anchors:
            a.YCoordinate += 150


@fault(MARKS, "the anchor of e is 90 units off to the side", "layout.anchors")
def anchor_aside(F):
    attached(F, "e")
    for _, anchors in anchors_of(F, "e"):
        for a in anchors:
            a.XCoordinate += 90


@fault(MARKS, "o has lost its anchors", "layout.marks")
def base_lost(F):
    for st, i in attached(F, "o"):
        del st.BaseCoverage.glyphs[i], st.BaseArray.BaseRecord[i]
        st.BaseArray.BaseCount -= 1


@fault(MARKS, "the combining breve has lost its anchor", "layout.marks")
def mark_lost(F):
    name, found = F.n("\u0306"), False
    for st in subtables(F.f, "GPOS"):
        if type(st).__name__ == "MarkBasePos" and name in st.MarkCoverage.glyphs:
            i, found = st.MarkCoverage.glyphs.index(name), True
            if len(st.MarkCoverage.glyphs) == 1:
                st.MarkCoverage.glyphs = [F.n("a")]
            else:
                del st.MarkCoverage.glyphs[i], st.MarkArray.MarkRecord[i]
                st.MarkArray.MarkCount -= 1
    if not found:
        raise Absent("the breve has no anchor")


@fault(MARKS, "the combining dieresis is a base glyph in GDEF", missed="the glyph classes of GDEF are not checked yet: eight sound families of twenty have marks without one")
def mark_class(F):
    F.table("GDEF").GlyphClassDef.classDefs[F.n("\u0308")] = 1


def ligatures(F):
    out = {(first, *x.Component): (st, x) for st in subtables(F.f, "GSUB") if type(st).__name__ == "LigatureSubst" for first, xs in st.ligatures.items() for x in xs}
    f, i, l = (F.n(c) for c in "fil")
    if not all(k in out for k in ((f, i), (f, l))):
        raise Absent("no fi and fl")
    return out, f, i, l


@fault(MARKS, "f + i gives the ligature fl", "layout.ligatures")
def ligature_mixed(F):
    found, f, i, l = ligatures(F)
    found[f, i][1].LigGlyph = found[f, l][1].LigGlyph


@fault(MARKS, "the rule for ffi stands after ff and never applies", "layout.ligatures")
def ligature_order(F):
    found, f, i, _ = ligatures(F)
    if (f, f, i) not in found or (f, f) not in found:
        raise Absent("no ff and ffi")
    short = found[f, f][1]
    found[f, f, i][0].ligatures[f].sort(key=lambda x: x is not short)


# ------------------------------------------------------------------ variable fonts

@fault(VARIABLE, "a point of n jumps 60 units towards the heavy end", missed="a jump of one point is not told from a design yet")
def jump(F):
    t = next(x for x in F.f["gvar"].variations[F.n("n")] if x.axes.get("wght", (0, 0, 0))[1] > 0)
    i = next(i for i, c in enumerate(t.coordinates) if c)
    t.coordinates[i] = (t.coordinates[i][0] + 60, t.coordinates[i][1] + 60)


@fault(VARIABLE, "@ does not change along the axes", "vf.frozen")
def frozen(F):
    F.f["gvar"].variations[F.n("@")] = []


@fault(VARIABLE, "the width of H grows, its outline does not", "vf.frozen")
def width_only(F):
    for t in F.f["gvar"].variations[F.n("H")]:
        k = len(t.coordinates) - 4
        t.coordinates = [(0, 0)] * k + list(t.coordinates[k:])


@fault(VARIABLE, "the instance Bold stands at 600", "vf.instance_names")
def instance_place(F):
    name = F.f["name"].getDebugName
    bold = [i for i in F.f["fvar"].instances if name(i.subfamilyNameID) == "Bold"]
    if not bold:
        raise Absent("no Bold")
    for i in bold:
        i.coordinates["wght"] = 600


@fault(VARIABLE, "STAT does not name one of the weights", "vf.stat")
def stat_gap(F):
    table, name = F.table("STAT"), F.f["name"].getDebugName
    keep = [a for a in table.AxisValueArray.AxisValue if "Medium" not in (name(a.ValueNameID) or "")]
    if len(keep) == len(table.AxisValueArray.AxisValue):
        raise Absent("no Medium")
    table.AxisValueArray.AxisValue, table.AxisValueArray.AxisCount = keep, len(keep)


@fault(VARIABLE, "the widths in HVAR are not those of gvar", "vf.var_tables")
def hvar(F):
    for data in F.table("HVAR").VarStore.VarData:
        for r in data.Item:
            r[:] = [0] * len(r)


@fault(VARIABLE, "two instances have one name", "vf.instance_names")
def instance_twice(F):
    i = F.f["fvar"].instances
    i[-1].subfamilyNameID = i[-2].subfamilyNameID


@fault(VARIABLE, "the weight axis ends at 1500", "vf.axes")
def axis_range(F):
    next(a for a in F.f["fvar"].axes if a.axisTag == "wght").maxValue = 1500


# ------------------------------------------------------------------ planting and counting

def plant(item, files, style, folder):
    """Damages a copy of the family. Returns the paths to inspect; files that did not change are the originals."""
    F = Family(files, style)
    item.make(F)
    paths = []
    for key, path in F.files.items():
        if key in F.open:
            path = os.path.join(folder, key)
            F.open[key].save(path, reorderTables=None)
        paths.append((path, key))
    return paths


def plant_many(ids, files, style, folder):
    """Several defects at once in one style: a font with plenty to say."""
    return plant(Fault("many", None, None, lambda F: [f.make(F) for f in FAULTS if f.id in ids], None, None), files, style, folder)


def findings(paths, only=None):
    """{what tells one finding from another: the finding} of a run, with every glyph and value in the key."""
    from core.inspection import run
    r = run(paths, only=only, ots={rel: "ok" for _, rel in paths})
    if r["errors"]:
        raise RuntimeError(r["errors"])
    return {(i["check"], i["action"], i["summary"], str(i["measured"]), "|".join(map(str, i["glyphs"])), "|".join(sorted(i["files"]))): i for i in r["issues"]}


def asked(before, after):
    """The checks that ask for something now and did not before."""
    return sorted({i["check"] for k, i in after.items() if k not in before and i["action"] != "ok"})


def fits(item, files):
    """Defects of variable fonts go into a variable font, those of a family into a family."""
    return ("fvar" in TTFont(files[0], lazy=True)) == (item.group == VARIABLE)


def trial(job):
    ident, files, style, before = job
    item = next(f for f in FAULTS if f.id == ident)
    with tempfile.TemporaryDirectory(prefix="fault-") as folder:
        try:
            paths = plant(item, files, style, folder)
        except Absent as why:
            return ident, None, str(why)
        after = findings(paths)
        quiet = sorted({i["check"] for k, i in after.items() if k not in before and i["action"] == "ok"})
        return ident, asked(before, after), quiet


def count(files, style=None, groups=None, jobs=5):
    """{id: [checks that notice it] or None when it cannot be planted}, printed as a table."""
    before = dict.fromkeys(findings([(p, os.path.basename(p)) for p in files]))
    wanted = [f for f in FAULTS if fits(f, files) and (not groups or any(g in f.group for g in groups))]
    with Pool(jobs) as pool:
        got = pool.map(trial, [(f.id, files, style, before) for f in wanted], chunksize=1)
    result = {ident: (found, more) for ident, found, more in got}
    total = Counter()
    for group in dict.fromkeys(f.group for f in wanted):
        rows = [f for f in wanted if f.group == group]
        planted = [f for f in rows if result[f.id][0] is not None]
        noticed = [f for f in planted if result[f.id][0]]
        total.update(planted=len(planted), noticed=len(noticed))
        print(f"\n{group}: {len(noticed)} of {len(planted)} noticed")
        for f in rows:
            found, more = result[f.id]
            mark = "-" if found is None else "yes" if found else "NO"
            print(f"  {mark:4}{f.title}: " + (more if found is None else ", ".join(found) or ("Harmless only: " + ", ".join(more) if more else f.missed or "nothing")))
    print(f"\n{total['noticed']} of {total['planted']} noticed")
    return {k: found for k, (found, _) in result.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fonts", nargs="*", help="TrueType files of one family; without them, the drawn family")
    ap.add_argument("--style", default="Bold", help="the style to damage, as in its file name")
    ap.add_argument("--only", help="groups, e.g. drawing,kerning")
    ap.add_argument("--json")
    args = ap.parse_args()
    groups, start = args.only.split(",") if args.only else None, time.time()
    if args.fonts:
        result = count(args.fonts, args.style if len(args.fonts) > 1 else None, groups)
    else:
        import sketch
        with tempfile.TemporaryDirectory(prefix="sketch-") as folder:
            result = count(sketch.family(folder), "Bold", groups)
            if not groups or any(g in VARIABLE for g in groups):
                result.update(count(sketch.variable(folder), None, groups))
    print(f"{time.time() - start:.0f} s")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1)


if __name__ == "__main__":
    main()
