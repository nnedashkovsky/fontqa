"""Outline hygiene in the built font (category C, scope "outline").

Source-level checks (fractional coordinates, nodes on extremes) usually run on
.glyphs or .ufo files; these are their binary counterparts, so a delivery can be checked without its source. They run once
per distinct glyf/CFF table and look at a glyph's own contours only: a
component's outlines are checked in the component glyph itself.

The extrema tolerance follows the em (0.2 %): below that the bulge is smaller than
anything a screen or a printer shows, and conversion to quadratics makes such bulges
by itself.
"""

import math

from fontTools.pens.basePen import decomposeQuadraticSegment

from . import Hit, check, sfnt
from .. import limits
from ..figures import CANDIDATES, contour_path, place
from ..fontview import glyph_label


def _contours(view, name):
    contour = []
    for op, args in view.recording(name):
        if op == "moveTo":
            contour = [(op, args)]
        elif op in ("closePath", "endPath"):
            if contour:
                yield contour
            contour = []
        elif op == "addComponent":
            continue
        else:
            contour.append((op, args))
    if contour:
        yield contour


def _quads(cur, pts):
    for off, on in (decomposeQuadraticSegment(pts) if len(pts) > 2 else [tuple(pts)]):
        yield "quad", (cur, off, on)
        cur = on


def _segments(contour):
    """(kind, points) with absolute start point; kind is 'line', 'cubic' or 'quad'."""
    op, args = contour[0]
    if op == "qCurveTo" and args[-1] is None:
        # a TrueType contour made only of off-curve points: every on-curve is implied
        offs = list(args[:-1])
        start = ((offs[-1][0] + offs[0][0]) / 2, (offs[-1][1] + offs[0][1]) / 2)
        yield from _quads(start, offs + [start])
        return
    start = cur = args[0]
    for op, args in contour[1:]:
        if op == "lineTo":
            yield "line", (cur, args[0])
            cur = args[0]
        elif op == "curveTo":
            yield "cubic", (cur,) + tuple(args)
            cur = args[-1]
        elif op == "qCurveTo":
            pts = list(args)
            for seg in _quads(cur, pts):
                yield seg
            cur = pts[-1]
    if cur != start:
        yield "line", (cur, start)


def _extremum_overshoot(kind, pts):
    """Largest distance by which the curve leaves its endpoints' range on x or y."""
    worst = 0.0
    for axis in (0, 1):
        vals = [p[axis] for p in pts]
        lo, hi = min(vals[0], vals[-1]), max(vals[0], vals[-1])
        ts = []
        if kind == "cubic":
            p0, p1, p2, p3 = vals
            a, b, c = p3 - 3 * p2 + 3 * p1 - p0, 2 * (p2 - 2 * p1 + p0), p1 - p0
            if abs(a) < 1e-9:
                if abs(b) > 1e-9:
                    ts.append(-c / b)
            else:
                d = b * b - 4 * a * c
                if d >= 0:
                    ts += [(-b + d ** 0.5) / (2 * a), (-b - d ** 0.5) / (2 * a)]
        elif kind == "quad":
            p0, p1, p2 = vals
            den = p0 - 2 * p1 + p2
            if abs(den) > 1e-9:
                ts.append((p0 - p1) / den)
        for t in ts:
            if 0.001 < t < 0.999:
                if kind == "cubic":
                    mt = 1 - t
                    e = mt ** 3 * p0 + 3 * mt * mt * t * p1 + 3 * mt * t * t * p2 + t ** 3 * p3
                else:
                    mt = 1 - t
                    e = mt * mt * p0 + 2 * mt * t * p1 + t * t * p2
                worst = max(worst, e - hi, lo - e)
    return worst


def _extrema_marks(contours, tol):
    """Where the curves leave the range of their end nodes: the extreme point, and the line it should not cross."""
    marks = []
    for kind, pts in (s for c in contours for s in _segments(c) if s[0] != "line"):
        for axis in (0, 1):
            vals = [p[axis] for p in pts]
            lo, hi = min(vals[0], vals[-1]), max(vals[0], vals[-1])
            if kind == "cubic":
                p0, p1, p2, p3 = vals
                a, b, c = p3 - 3 * p2 + 3 * p1 - p0, 2 * (p2 - 2 * p1 + p0), p1 - p0
                if abs(a) < 1e-9:
                    ts = [-c / b] if abs(b) > 1e-9 else []
                else:
                    d = b * b - 4 * a * c
                    ts = [(-b + d ** 0.5) / (2 * a), (-b - d ** 0.5) / (2 * a)] if d >= 0 else []
            else:
                p0, p1, p2 = vals
                den = p0 - 2 * p1 + p2
                ts = [(p0 - p1) / den] if abs(den) > 1e-9 else []
            for t in ts:
                if not 0.001 < t < 0.999:
                    continue
                at = _at(kind, pts, t)
                over = max(at[axis] - hi, lo - at[axis])
                if over > tol:
                    marks.append((over, {"at": [round(at[0], 1), round(at[1], 1)], "r": round(max(12, over * 5)),
                                         "edge": ["xy"[axis], round(hi if at[axis] > hi else lo, 1)],
                                         "note": f"{over:.1f} units past the node"}))
    marks.sort(key=lambda m: -m[0])
    return [m for _, m in marks]


def _at(kind, pts, t):
    """The point of a curve at t."""
    mt = 1 - t
    w = (mt ** 3, 3 * mt * mt * t, 3 * mt * t * t, t ** 3) if kind == "cubic" else (mt * mt, 2 * mt * t, t * t)
    return tuple(sum(k * p[axis] for k, p in zip(w, pts)) for axis in (0, 1))


def _dot(x, y, note, r=20):
    return {"at": [round(x, 1), round(y, 1)], "r": r, "note": note}


@check(id="outline.zero_length", category="C", scope="outline", applies=sfnt,
       title="No zero-length segments or contours",
       classification="Outlines / Hygiene / Zero-length segments",
       what="no segment ends where it starts and no contour collapses to a point or a line "
            "(TrueType: no point repeated on its contour)",
       basis="Node hygiene: rasterizers and hinting tools may mis-handle degenerate segments "
             "(usually harmless).",
       fix="Delete the duplicate nodes in the source.", severity="low", action="confirm")
def zero_length(v):
    hits, names, places = [], [], []
    glyf = v.font["glyf"] if v.facts.get("outline") == "glyf" else None
    for name in v.glyph_order:
        at = _zero_glyf(glyf, name) if glyf is not None else _zero_pen(v, name)
        if at:
            hits.append(f"{glyph_label(v, name)} ×{len(at)}")
            names.append(name)
            if len(places) < CANDIDATES:
                places.append(place(name, *(_dot(*m) for m in at)))
    if hits:
        yield Hit(key="zero-length segments", measured=f"{len(hits)} glyphs", expected="none",
                  glyphs=hits, names=names, places=places, summary=f"{len(hits)} glyphs have zero-length segments or degenerate contours")


def _zero_glyf(glyf, name):
    """Repeated points (on or off curve) and contours with fewer than 3 distinct points: [(x, y, what)]."""
    g = glyf[name]
    if g.numberOfContours <= 0:
        return []
    coords, ends, _ = g.getCoordinates(glyf)
    at, start = [], 0
    for end in ends:
        pts = list(coords[start:end + 1])
        start = end + 1
        if len(set(pts)) < 3:
            at.append((*pts[0], "a contour without an area"))
            continue
        at += [(*a, "the same point twice") for a, b in zip(pts, pts[1:] + pts[:1]) if a == b]
    return at


def _zero_pen(v, name):
    at = []
    for contour in _contours(v, name):
        segs = list(_segments(contour))
        pts = {p for _, seg in segs for p in seg}
        if len(pts) <= 1:
            at += [(*p, "a contour without an area") for p in pts] or [(*contour[0][1][0], "a contour without an area")]
            continue
        at += [(*seg[0], "a segment of zero length") for _, seg in segs if len(set(seg)) == 1]
    return at


@check(id="outline.extrema", category="C", scope="outline", applies=sfnt,
       title="Nodes on extremes",
       classification="Outlines / Hygiene / Extremes inside curves",
       what="no curve leaves the range of its end nodes horizontally or vertically by more than the "
            "tolerance (0.2 % of the em: 2 units of 1000, 4 of 2048)",
       basis="Horizontal and vertical extremes belong on nodes, in italics too; hinting, "
             "bounding boxes and overlap removal rely on it. Ornaments may skip them on purpose, "
             "and some foundries put italic nodes on slanted extremes — those glyphs are marked.",
       fix="Add nodes at the extremes in the source (Extremes: Balanced or Exact).", severity="low", action="confirm")
def extrema(v):
    upm = v.facts["metrics"]["upm"]
    tol = max(1.0, upm * limits.of(v, "outline.extrema") / 1000)
    large = max(upm * 0.01, 2 * tol)
    k = math.tan(math.radians(v.style.get("italic_angle") or 0))
    hits, slanted_only = [], 0
    for name in v.glyph_order:
        worst, count, worst_slanted = 0.0, 0, 0.0
        for contour in _contours(v, name):
            for kind, seg in _segments(contour):
                if kind == "line":
                    continue
                out = _extremum_overshoot(kind, seg)
                if out > tol:
                    count += 1
                    worst = max(worst, out)
                if k:  # the same segment with the italic slant removed
                    worst_slanted = max(worst_slanted, _extremum_overshoot(kind, tuple((x + y * k, y) for x, y in seg)))
        if count:
            if k and worst_slanted <= tol:  # nodes on slanted extremes: a way of drawing italics, not a slip
                slanted_only += 1
            else:
                hits.append((worst, f"{glyph_label(v, name)}: {count} × up to {worst:.1f}", name))
    if not hits:
        return
    hits.sort(reverse=True)
    big = sum(1 for w, _, _ in hits if w >= large)
    note = f"; {slanted_only} more have nodes on slanted extremes" if slanted_only else ""
    texture = _concentrated(hits, len(v.glyph_order))
    yield Hit(key="extremes inside curves", measured=f"{len(hits)} glyphs ({big} by {large:g}+ units{note})",
              expected=f"overshoot ≤ {tol:g}", glyphs=[h for _, h, _ in hits], action="ok" if texture else None,
              names=[n for _, _, n in hits], places=[place(n, *_extrema_marks(_contours(v, n), tol)) for _, _, n in hits[:CANDIDATES]],
              summary=f"{len(hits)} glyphs have extremes inside curves" + (", the font is drawn that way" if texture else
                      f", {big} of them by {large:g} units or more" if big else ""),
              severity="medium" if big and not texture else None)


@check(id="outline.fractional", category="C", scope="outline", applies=lambda v: v.facts.get("outline") in ("CFF", "CFF2"),
       title="Whole-unit coordinates in CFF outlines",
       classification="Outlines / Hygiene / Fractional coordinates",
       what="CFF charstrings contain only whole-unit coordinates",
       basis="Fractional points come from scaling or interpolation and round differently per app; "
             "TrueType rounds at export, CFF keeps them.",
       fix="Round coordinates in the source (Round Coordinates and Metrics) and export again.", severity="low", action="confirm")
def fractional(v):
    hits, names, places = [], [], []
    for name in v.glyph_order:
        at = [p for op, args in v.recording(name) if op not in ("addComponent", "closePath", "endPath")
              for p in args if p is not None and (p[0] != int(p[0]) or p[1] != int(p[1]))]
        if at:
            hits.append(f"{glyph_label(v, name)} ×{len(at)}")
            names.append(name)
            if len(places) < CANDIDATES:
                places.append(place(name, *(_dot(x, y, "not on a whole unit", 6) for x, y in at)))
    if hits:
        yield Hit(key="fractional coordinates", measured=f"{len(hits)} glyphs", expected="integers",
                  glyphs=hits, names=names, places=places, summary=f"{len(hits)} glyphs have fractional coordinates")


# ------------------------------------------------------------------ direction and leftovers

def _flatten(segs, steps=6):
    """Polygon of a contour: segment ends, curves sampled."""
    poly = []
    for kind, pts in segs:
        poly.append(pts[0])
        if kind == "line":
            continue
        for i in range(1, steps):
            t = i / steps
            mt = 1 - t
            if kind == "cubic":
                p0, p1, p2, p3 = pts
                poly.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                             mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
            else:
                p0, p1, p2 = pts
                poly.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0], mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))
    return poly


def _area(poly):
    """Signed area: positive when the contour runs counterclockwise (y up)."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1])) / 2


def _inside(point, poly):
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def _glyf_contours(glyf, name):
    """[(points, on-curve flags)] of a simple TrueType glyph, from its coordinates; None for composites and empty glyphs."""
    g = glyf[name]
    if g.numberOfContours <= 0:
        return None
    coords, ends, flags = g.getCoordinates(glyf)
    out, start = [], 0
    for end in ends:
        out.append((list(coords[start:end + 1]), [bool(f & 1) for f in flags[start:end + 1]]))
        start = end + 1
    return out


def _contained(poly, other):
    """Most of the contour's points lie inside the other contour (a single point on a shared edge says nothing)."""
    step = max(1, len(poly) // 9)
    sample = poly[::step][:9]
    return sum(_inside(p, other) for p in sample) * 2 > len(sample)


def _curve_polygon(pts, on):
    """Points that lie on a TrueType contour: its on-curve points, the implied ones, and the middle of every curve.

    The control points themselves lie outside the curve: a polygon of them makes a counter look larger than the
    outer contour around it (that is how a correct zero was reported in 0.11.0).
    """
    n, out = len(pts), []
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        if on[i]:
            out.append(p)
            continue
        o = pts[i - 1]
        start = o if on[i - 1] else ((o[0] + p[0]) / 2, (o[1] + p[1]) / 2)
        end = q if on[(i + 1) % n] else ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        out.append(((start[0] + 2 * p[0] + end[0]) / 4, (start[1] + 2 * p[1] + end[1]) / 4))
        if not on[(i + 1) % n]:
            out.append(end)
    return out


def _reversed_outer(polys):
    """The contours (their numbers) that run counterclockwise without lying inside a larger one: TrueType wants outer contours clockwise."""
    polys = [(p, _area(p) if len(p) >= 3 else 0) for p in polys]
    bad = []
    for i, (poly, area) in enumerate(polys):
        if area <= 1:  # clockwise, or too small to tell
            continue
        if not any(_contained(poly, other) for j, (other, a) in enumerate(polys) if j != i and abs(a) > abs(area)):
            bad.append(i)
    return bad


def _wrong_direction_glyf(glyf, name):
    return _reversed_outer([_curve_polygon(pts, on) for pts, on in _glyf_contours(glyf, name) or []])


def _wrong_direction(v, name):
    """The same answer from the drawn segments, finely sampled: slow, the reference the tests hold the fast path to."""
    return _reversed_outer([_flatten(list(_segments(c)), 16) for c in _contours(v, name)])


def _concentrated(hits, total):
    """A rule that fires in a large part of the glyphs describes the drawing, not a slip."""
    return total >= 20 and len(hits) > 0.4 * total


@check(id="outline.direction", confirm=lambda vs: f"{sum(v.facts['glyphs']['count'] for v in vs):,} glyphs in {len(vs)} files, outer contours clockwise", category="C", scope="outline", applies=lambda v: v.facts.get("outline") == "glyf",
       title="Outer contours run clockwise",
       classification="Outlines / Contour direction / Outer contours counterclockwise",
       what="in TrueType outlines every outer contour runs clockwise (the filled side is on the right)",
       basis="OpenType spec, TrueType fundamentals: 'the black space will always be to the right'. Rasterizers and "
             "hinting that follow the convention misjudge a counterclockwise outer contour.",
       fix="Reverse the direction of the listed glyphs' outer contours in the source (Glyphs: Path > Correct Path Direction).",
       severity="low", action="confirm")
def direction(v):
    hits, names, places, total = [], [], [], 0
    glyf = v.font["glyf"]
    for name in v.glyph_order:
        bad = _wrong_direction_glyf(glyf, name)
        total += 1
        if bad:
            hits.append(f"{glyph_label(v, name)} ×{len(bad)}")
            names.append(name)
            if len(places) < CANDIDATES:
                places.append(place(name, *_direction_marks(v, name, bad)))
    if _concentrated(hits, total):
        yield Hit(key="direction across the font", measured=f"{len(hits)} of {total} glyphs", expected="clockwise outer contours",
                  action="ok", summary=f"outer contours are counterclockwise in {len(hits)} of {total} glyphs: the whole font is built that way")
    elif hits:
        yield Hit(key="outer contours counterclockwise", measured=f"{len(hits)} glyphs", expected="clockwise",
                  glyphs=hits, names=names, places=places, summary=f"{len(hits)} glyphs have counterclockwise outer contours")


def _direction_marks(v, name, numbers):
    """The contours and an arrow along the longest side of each, the way it runs now."""
    marks = []
    for i, contour in enumerate(_contours(v, name)):
        if i in numbers:
            poly = _flatten(list(_segments(contour)))
            a, b = max(zip(poly, poly[1:] + poly[:1]), key=lambda s: math.dist(*s))
            marks.append({"contour": contour_path(contour), "arrow": [round(x) for x in (*a, *b)], "note": "runs counterclockwise"})
    return marks


def _leftovers_glyf(glyf, name):
    """The same finding from a TrueType glyph's points: a line that turns back on itself between on-curve points, or a thin triangle."""
    contours = _glyf_contours(glyf, name)
    at = []
    for pts, on in contours or []:
        k = len(pts)
        if k == 3 and all(on):
            sides = [math.dist(pts[i], pts[(i + 1) % 3]) for i in range(3)]
            if max(sides) > 0 and 2 * abs(_area(pts)) / max(sides) < 2:
                at.append((*pts[0], "a sliver"))
                continue
        for i in range(k):
            if not (on[i - 1] and on[i] and on[(i + 1) % k]):
                continue
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % k]
            u, w = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
            lu, lw = math.hypot(*u), math.hypot(*w)
            if lu > 0 and lw > 0 and (u[0] * w[0] + u[1] * w[1]) / (lu * lw) < -0.9995:
                at.append((*b, "the line turns back here"))
    return at


def _leftovers(v, name):
    """Contours that go back along themselves: 2-point loops, thin triangles, spikes (a line that returns on its own path)."""
    at = []
    for contour in _contours(v, name):
        segs = list(_segments(contour))
        lines = [pts for kind, pts in segs if kind == "line"]
        if len(segs) == 3 and len(lines) == 3:  # a thin triangle: the smallest height is a sliver
            poly = [pts[0] for _, pts in segs]
            sides = [math.dist(poly[i], poly[(i + 1) % 3]) for i in range(3)]
            if max(sides) > 0 and 2 * abs(_area(poly)) / max(sides) < 2:
                at.append((*poly[0], "a sliver"))
                continue
        for (k1, a), (k2, b) in zip(segs, segs[1:] + segs[:1]):
            if k1 != "line" or k2 != "line":
                continue
            u, w = (a[1][0] - a[0][0], a[1][1] - a[0][1]), (b[1][0] - b[0][0], b[1][1] - b[0][1])
            lu, lw = math.hypot(*u), math.hypot(*w)
            if lu > 0 and lw > 0 and (u[0] * w[0] + u[1] * w[1]) / (lu * lw) < -0.9995:
                at.append((*a[1], "the line turns back here"))
    return at


@check(id="outline.overlap_leftovers", category="C", scope="outline", applies=sfnt,
       title="No leftovers of overlap removal",
       classification="Outlines / Contour points / Contours that retrace themselves",
       what="no two-point contours, thin three-point contours or spikes (a line that turns back along its own path)",
       basis="Merging overlaps can leave a contour that covers no area; it draws nothing but adds points, "
             "and in a variable font it breaks the match between masters (usually harmless).",
       fix="Remove the leftover contours or points in the source after overlap removal (Glyphs: Remove Overlap, then Tidy Up Paths).",
       severity="low", action="confirm")
def overlap_leftovers(v):
    hits, names, places, total = [], [], [], 0
    glyf = v.font["glyf"] if v.facts.get("outline") == "glyf" else None
    for name in v.glyph_order:
        at = _leftovers_glyf(glyf, name) if glyf is not None else _leftovers(v, name)
        total += 1
        if at:
            hits.append(f"{glyph_label(v, name)} ×{len(at)}")
            names.append(name)
            if len(places) < CANDIDATES:
                places.append(place(name, *(_dot(*m) for m in at)))
    if _concentrated(hits, total):
        yield Hit(key="leftovers across the font", measured=f"{len(hits)} of {total} glyphs", expected="none", action="ok",
                  summary=f"{len(hits)} of {total} glyphs have contours that retrace themselves: the drawing is built that way")
    elif hits:
        yield Hit(key="contours that retrace themselves", measured=f"{len(hits)} glyphs", expected="none", glyphs=hits, names=names, places=places,
                  summary=f"{len(hits)} glyphs have contours that retrace themselves (leftovers of overlap removal)")
