"""What the contours of a glyph do to each other (category C, scope "outline"): fill a counter, cut a gap, lie there for nothing.

The geometry is in core/shapes.py: one walk over the font (`survey`) answers all of them. None of these checks has a taste:
a counter is either white or it is not.
"""

import math

from . import Hit, check, sfnt, static
from .. import shapes
from ..figures import CANDIDATES, contour_path, place
from ..fontview import glyph_label
from .outline import _area, _contours, _dot, _flatten, _segments


def _found(v, kind):
    """[(glyph name, what the survey says)] of one kind, in the order of the font."""
    return [(n, g[kind]) for n, g in shapes.survey(v)["glyphs"].items() if g[kind]]


def _looked(vs):
    return sum(shapes.survey(v)["looked"] for v in vs if "contours surveyed" in v._cache)


def _marks(v, name, numbers, note, arrow=False):
    """The contours with these numbers, coloured; an arrow along the longest side shows which way they run."""
    marks = []
    for i, contour in enumerate(_contours(v, name)):
        if i in numbers:
            mark = {"contour": contour_path(contour), "note": note}
            if arrow:
                poly = _flatten(list(_segments(contour)))
                a, b = max(zip(poly, poly[1:] + poly[:1]), key=lambda s: math.dist(*s))
                mark["arrow"] = [round(x) for x in (*a, *b)]
            marks.append(mark)
    return marks


def _filled(v):
    """[(glyph, numbers of the contours that should be white)]: a contour that stands clear inside the black and runs its way."""
    upm = v.facts["metrics"]["upm"] or 1000
    out = []
    for name, one in shapes.survey(v)["glyphs"].items():
        bad = [i for i, fills in one["doubled"] if fills]
        if one["hidden"]:
            polys = shapes.polygons(v, name)
            bad += [i for i, j in one["hidden"] if abs(_area(polys[i])) > 0.0004 * upm * upm and shapes.clearance(polys[i], polys[j]) >= 0.004 * upm]
        if bad:
            out.append((name, bad))
    return out


def _n(count, what):
    return f"{count} {what}{'s' if count != 1 else ''}"


def _some(v, names, most=6):
    said = [chr(cp) if (cp := v.char_of(n)) and chr(cp).isprintable() and not chr(cp).isspace() else n for n in names]
    return ", ".join(said[:most]) + (f" and {len(said) - most} more" if len(said) > most else "")


@check(id="outline.filled", category="C", scope="outline", applies=sfnt,
       confirm=lambda vs: f"{_looked(vs):,} glyphs: every counter is white, no stroke is cut",
       title="Counters are white, strokes are whole",
       classification="Outlines / Contour direction / Counters filled, gaps cut",
       what="no counter is black because its contour runs the same way as the contour around it, and no two contours that run "
            "opposite ways cross and leave a white gap",
       basis="Fonts are filled by the nonzero rule: contours that run one way add up, contours that run opposite ways cancel out. "
             "So the direction of a contour decides whether it is black or white.",
       fix="Correct the direction of the listed contours in the source (Glyphs: Path > Correct Path Direction) and look at the glyph.",
       severity="high", symptoms=("All applications: a letter is a blot where it should have a counter, or has a white gap in a stroke",))
def filled(v):
    bad = _filled(v)
    if bad:
        names = [n for n, _ in bad]
        yield Hit(key="counters filled in", measured=_n(len(bad), "glyph"), expected="none", names=names, glyphs=[glyph_label(v, n) for n in names],
                  places=[place(n, *_marks(v, n, set(c), "should be white: runs the way of the contour around it", arrow=True)) for n, c in bad[:CANDIDATES]],
                  summary=f"{_n(len(bad), 'glyph')} with a filled counter: {_some(v, names)}")
    cut = _found(v, "cuts")
    if cut:
        names = [n for n, _ in cut]
        yield Hit(key="gaps where contours cross", measured=_n(len(cut), "glyph"), expected="none", names=names, glyphs=[glyph_label(v, n) for n in names],
                  places=[place(n, *(_dot(x, y, "white where the contours overlap", 30) for _, _, x, y in c)) for n, c in cut[:CANDIDATES]],
                  summary=f"{_n(len(cut), 'glyph')} with a white gap where contours of opposite directions overlap: {_some(v, names)}")


@check(id="outline.stray", category="C", scope="outline", applies=sfnt,
       confirm=lambda vs: f"{_looked(vs):,} glyphs: no contour is there twice, none lies under the letter",
       title="No contour is there for nothing",
       classification="Outlines / Contours / Doubled and hidden contours, specks",
       what="no contour lies in the same place twice, none is hidden inside the black of the letter, none is a speck of a few units",
       basis="Such contours are left behind by pasting, by removing overlaps and by clicks in the edit view. The letter looks right, but its "
             "edges get darker on screen where a contour is doubled, and outlined text shows the extra lines.",
       fix="Delete the extra contours in the source.", severity="low", action="confirm")
def stray(v):
    filled_in = {n: set(c) for n, c in _filled(v)}
    twice = [(n, [i for i, _ in c if i not in filled_in.get(n, ())]) for n, c in _found(v, "doubled")]
    under = [(n, [i for i, _ in c if i not in filled_in.get(n, ())]) for n, c in _found(v, "hidden")]
    for key, rows, note, text, action in (
            ("contours there twice", twice, "there twice", "with a contour that lies there twice", "fix"),
            ("contours hidden in the letter", under, "inside the black: nobody sees it", "with a contour hidden inside the letter", None),
            ("specks", _found(v, "specks"), "a speck", "with a speck of a few units", None)):
        rows = [(n, c) for n, c in rows if c]
        if rows:
            names = [n for n, _ in rows]
            yield Hit(key=key, measured=_n(len(rows), "glyph"), expected="none", names=names, glyphs=[glyph_label(v, n) for n in names], action=action,
                      places=[place(n, *_marks(v, n, set(c), note)) for n, c in rows[:CANDIDATES]], summary=f"{_n(len(rows), 'glyph')} {text}: {_some(v, names)}")


def _flagged(v, name):
    """TrueType can say that a glyph overlaps on purpose (OVERLAP_SIMPLE)."""
    if v.facts.get("outline") != "glyf":
        return False
    g = v.font["glyf"][name]
    return bool(getattr(g, "flags", None)) and bool(g.flags[0] & 0x40)


@check(id="outline.overlaps", category="C", scope="outline", applies=lambda v: sfnt(v) and static(v),
       confirm=lambda vs: f"{_looked(vs):,} glyphs without overlaps",
       title="Overlaps are removed",
       classification="Outlines / Contours / Overlaps in a static font",
       what="in a static font no contour crosses another contour or itself",
       basis="Overlapping parts belong in the source and in a variable font. In a static font they show as lines inside the letters as soon as "
             "text is outlined, stroked, cut or engraved, and some renderers leave gaps there.",
       fix="Export again with overlaps removed (Glyphs: Remove Overlap in the export dialog; fontmake does it by default). If they are "
           "removed, the listed glyphs cross by a few units: merge them by hand.",
       severity="low", symptoms=("Illustrator, Figma, plotters: lines appear inside letters when text is outlined or stroked",))
def overlaps(v):
    found = _found(v, "cross")
    if not found:
        return
    looked = shapes.survey(v)["looked"]
    names = [n for n, _ in found]
    many = len(found) >= 20 and len(found) > 0.05 * looked
    meant = all(_flagged(v, n) for n in names)
    of = f" of the {looked:,} looked at" if looked < len(v.glyph_order) else ""
    yield Hit(key="overlaps left in", measured=f"{_n(len(found), 'glyph')}{of}", expected="none", names=names, action="confirm" if meant else None, severity="medium" if many and not meant else None,
              glyphs=[f"{glyph_label(v, n)}: {'crosses itself' if c[0][0] == c[0][1] else 'contours cross'}" for n, c in found],
              places=[place(n, *(_dot(x, y, "crosses itself" if a == b else "contours cross", 30) for a, b, x, y in c)) for n, c in found[:CANDIDATES]],
              summary=f"{_n(len(found), 'glyph')} with overlaps: {_some(v, names)}" + (" (marked as overlapping on purpose)" if meant else ""))
