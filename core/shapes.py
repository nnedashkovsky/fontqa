"""The contours of a glyph as polygons, and what can be said about them: what covers what, what crosses what.

Glyphs are filled by the nonzero rule: a point is black when the contours around it do not cancel out. So a contour that
lies in the black and runs the way of the contour around it changes nothing on the screen. It is a counter that got filled,
or a leftover. And two contours that run opposite ways and cross leave a white gap where they overlap.

`survey` walks over the glyphs once and keeps what it found for the checks that ask.
"""

import math

from .checks.outline import _area, _contours, _curve_polygon, _flatten, _segments

FINE = 16            # steps per curve when a crossing is looked at closely
NEAR = 0.6           # units an edge must go past another one to cross it
CROWD = 40           # contours in one glyph beyond which it is a pattern or a picture, not a letter
MANY = 6000          # glyphs beyond which a font is looked at in samples
SAMPLE = 4000


# ------------------------------------------------------------------ polygons

def polygons(v, name, steps=0):
    """[polygon] of the contours a glyph draws itself; components are looked at in their own glyphs.

    `steps`: points per curve; 0 for a quick answer (the points on a TrueType contour and the middle of its curves).
    """
    if v.facts.get("outline") == "glyf" and not steps and not v.is_source:
        glyf = v.font["glyf"]
        g = glyf[name]
        if g.numberOfContours <= 0:
            return []
        coords, ends, flags = g.getCoordinates(glyf)
        out, start = [], 0
        for end in ends:
            out.append(_curve_polygon(list(coords[start:end + 1]), [bool(f & 1) for f in flags[start:end + 1]]))
            start = end + 1
        return out
    if not steps and v.facts.get("outline") != "glyf":
        return _quick(v.recording(name))
    return [_flatten(list(_segments(c)), steps or 4) for c in _contours(v, name)]


def _quick(ops):
    """Polygons of a CFF glyph from its recorded operations: three points on every curve."""
    out, poly, x0, y0 = [], [], 0, 0
    for op, a in ops:
        if op == "curveTo":
            (x1, y1), (x2, y2), (x3, y3) = a
            poly += [(.421875 * (x0 + x1) + .140625 * x2 + .015625 * x3, .421875 * (y0 + y1) + .140625 * y2 + .015625 * y3),
                     (.125 * (x0 + x3) + .375 * (x1 + x2), .125 * (y0 + y3) + .375 * (y1 + y2)),
                     (.015625 * x0 + .140625 * x1 + .421875 * (x2 + x3), .015625 * y0 + .140625 * y1 + .421875 * (y2 + y3)), (x3, y3)]
            x0, y0 = x3, y3
        elif op == "lineTo":
            poly.append(a[0])
            x0, y0 = a[0]
        elif op == "moveTo":
            poly = [a[0]]
            x0, y0 = a[0]
        elif op in ("closePath", "endPath"):
            if len(poly) > 1 and poly[0] == poly[-1]:
                poly.pop()
            out.append(poly)
            poly = []
    return out


def at_location(v, name, location, steps=6):
    """The same at another place of a variable font, components drawn out."""
    from .snapshot import contours
    gs = v._memo(("rec", "glyph set", tuple(sorted(location.items()))), lambda: v.font.getGlyphSet(location=location))
    return [_flat(c, steps) for c in contours(gs, name)]


def _flat(contour, steps):
    from fontTools.pens.basePen import decomposeQuadraticSegment
    segs = []
    for op, *pts in contour:
        if op == "lineTo":
            segs.append(("line", pts))
        elif op == "curveTo":
            segs.append(("cubic", pts))
        else:
            cur, rest = pts[0], pts[1:]
            for off, on in (decomposeQuadraticSegment(rest) if len(rest) > 2 else [tuple(rest)] if len(rest) == 2 else []):
                segs.append(("quad", (cur, off, on)))
                cur = on
    return _flatten(segs, steps) if segs else []


def box(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def winding(point, poly):
    """How many times a contour goes around a point: counterclockwise counts up."""
    x, y = point
    n, (x1, y1) = 0, poly[-1]
    for x2, y2 in poly:
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            n += 1 if y2 > y1 else -1
        x1, y1 = x2, y2
    return n


def _just_inside(poly, sign, most=8, step=0.75):
    """Points a hair inside the contour, at the middle of its longest edges."""
    edges = sorted(zip(poly, poly[1:] + poly[:1]), key=lambda e: -math.dist(*e))[:most]
    out = []
    for (x1, y1), (x2, y2) in edges:
        n = math.dist((x1, y1), (x2, y2))
        if n:
            out.append(((x1 + x2) / 2 - sign * step * (y2 - y1) / n, (y1 + y2) / 2 + sign * step * (x2 - x1) / n))
    return out


# ------------------------------------------------------------------ what covers what

def hidden(polys, boxes=None):
    """[(contour, the smallest contour around it)]: contours that lie in the black and leave it black, so nobody sees them."""
    if len(polys) < 2:
        return []
    boxes = boxes or [box(p) if p else None for p in polys]
    areas = {}

    def area(k):
        if k not in areas:
            areas[k] = _area(polys[k]) if len(polys[k]) > 2 else 0
        return areas[k]
    out = []
    for i, p in enumerate(polys):
        b = boxes[i]
        if not b:
            continue
        x0, y0, x1, y1 = b
        holders = [j for j, c in enumerate(boxes) if c and c[0] <= x0 and c[1] <= y0 and c[2] >= x1 and c[3] >= y1 and j != i]
        if not holders or not area(i):
            continue
        holders = [j for j in holders if abs(area(j)) > abs(area(i)) * 1.001]
        if not holders:
            continue
        sign = 1 if area(i) > 0 else -1
        near = [q for j, q in enumerate(polys) if j != i and len(q) > 2 and _meet(boxes[j], b)]
        points = _just_inside(p, sign)
        if points and all((others := sum(winding(pt, q) for q in near)) and others + winding(pt, p) for pt in points):
            around = [j for j in holders if all(winding(pt, polys[j]) for pt in points)]
            if around:
                out.append((i, min(around, key=lambda j: abs(area(j)))))
    return out


def _meet(a, b):
    return a and a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def doubled(polys, boxes=None):
    """[(contour, True when its inside is black only because it is there twice)]."""
    boxes = boxes or [box(p) if p else None for p in polys]
    if len(set(boxes)) == len(boxes):
        return []
    out, seen = [], {}
    for i, p in enumerate(polys):
        if len(p) < 3 or boxes.count(boxes[i]) < 2:
            continue
        key = frozenset((round(x, 1), round(y, 1)) for x, y in p)
        if key in seen and _area(p) * _area(polys[seen[key]]) > 0:
            sign = 1 if _area(p) > 0 else -1
            fills = all(not sum(winding(pt, q) for j, q in enumerate(polys) if j != i and len(q) > 2) for pt in _just_inside(p, sign, 4))
            out.append((i, fills))
        seen.setdefault(key, i)
    return out


def specks(polys, small, boxes=None):
    """Contours smaller than `small` both ways, one or two in a glyph that is much larger."""
    boxes = boxes or [box(p) if p else None for p in polys]
    tiny = [i for i, b in enumerate(boxes) if b and b[2] - b[0] < small and b[3] - b[1] < small]
    if not 0 < len(tiny) <= 2 or len(tiny) == len(polys):
        return []
    return tiny if max(max(b[2] - b[0], b[3] - b[1]) for b in boxes if b) > 20 * small else []


def clearance(poly, other):
    """The smallest distance from the points of one contour to the edge of another."""
    best = math.inf
    for (x1, y1), (x2, y2) in zip(other, other[1:] + other[:1]):
        dx, dy = x2 - x1, y2 - y1
        n = dx * dx + dy * dy
        for x, y in poly:
            t = 0 if not n else max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / n))
            best = min(best, (x - x1 - t * dx) ** 2 + (y - y1 - t * dy) ** 2)
    return math.sqrt(best)


# ------------------------------------------------------------------ what crosses what

def crossings(polys, near=NEAR, most=1):
    """[(contour, contour, x, y)]: places where an edge goes through another, of the same contour or of two; `most` is enough.

    Contours that only touch, or share an edge, do not cross. Edges stand from left to right; each is held against those that
    begin before it ends.
    """
    edges = []
    for n, p in enumerate(polys):
        if not p:
            continue
        x1, y1 = p[-1]
        for x2, y2 in p:
            if x1 != x2 or y1 != y2:
                edges.append((x1, x2, y1, y2, n) if x1 <= x2 else (x2, x1, y2, y1, n))  # from its left end to its right end
            x1, y1 = x2, y2
    edges.sort()
    out, total = [], len(edges)
    for i, (x1, x2, y1, y2, n) in enumerate(edges):
        low, high = (y1, y2) if y1 < y2 else (y2, y1)
        dx, dy = x2 - x1, y2 - y1
        for k in range(i + 1, total):
            x3, x4, y3, y4, m = edges[k]
            if x3 >= x2:
                break
            if y3 <= low and y4 <= low or y3 >= high and y4 >= high:
                continue
            s3, s4 = dx * (y3 - y1) - dy * (x3 - x1), dx * (y4 - y1) - dy * (x4 - x1)
            if s3 * s4 >= 0:
                continue
            ex, ey = x4 - x3, y4 - y3
            s1, s2 = ex * (y1 - y3) - ey * (x1 - x3), ex * (y2 - y3) - ey * (x2 - x3)
            if s1 * s2 >= 0 or min(abs(s3), abs(s4)) < near * math.hypot(dx, dy) or min(abs(s1), abs(s2)) < near * math.hypot(ex, ey):
                continue
            t = s1 / (s1 - s2)
            out.append((n, m, x1 + t * dx, y1 + t * dy))
            if len(out) >= most:
                return out
    return out


def cuts(polys, crossing, r=2.5):
    """Whether two contours cancel out where they cross: black on both sides, white where they overlap."""
    a, b, x, y = crossing
    if a == b:
        return False
    seen = {}
    for k in range(16):
        pt = (x + r * math.cos(k * math.pi / 8 + 0.1), y + r * math.sin(k * math.pi / 8 + 0.1))
        inside = (bool(winding(pt, polys[a])), bool(winding(pt, polys[b])))
        seen.setdefault(inside, set()).add(bool(sum(winding(pt, q) for q in polys if len(q) > 2)))
    return seen.get((True, True)) == {False} and seen.get((True, False)) == {True} and seen.get((False, True)) == {True}


# ------------------------------------------------------------------ one walk over the font

def ends(v):
    """The places of a variable font to look at: both ends of every axis, and the corners when there are two axes."""
    axes = (v.facts.get("variation") or {}).get("axes") or []
    spans = [(a["tag"], a["min"], a["max"]) for a in axes]
    out = [{tag: x} for tag, low, high in spans for x in (low, high)]
    if len(spans) == 2:
        (a, *xs), (b, *ys) = spans
        out += [{a: x, b: y} for x in xs for y in ys]
    return out


def survey(v):
    """{"glyphs": {name: {"hidden", "doubled", "specks", "cross", "cuts"}}, "looked": how many, "of": of how many}: what the contours of
    a font do to each other. Only glyphs with something to say are kept."""
    return v._memo("contours surveyed", lambda: _survey(v))


def _survey(v):
    order = v.glyph_order
    if len(order) > MANY:  # a CJK font: the glyphs of the European part, then every n-th
        first = [g for cp, g in sorted(v.cmap.items()) if cp < 0x2E80][:SAMPLE // 2]
        rest = [g for g in order if g not in set(first)]
        order = first + rest[::max(1, len(rest) // (SAMPLE - len(first)) + 1)]
    upm = v.facts["metrics"]["upm"] or 1000
    small = 0.008 * upm
    dot = v.cmap.get(0x2E)
    if dot and (b := v.bounds(dot)):  # in a hairline a dot is as small as a speck elsewhere
        small = min(small, 0.5 * max(b[2] - b[0], b[3] - b[1]))
    found = {}
    for name in order:
        polys = polygons(v, name)
        if not polys or len(polys) > CROWD:
            continue
        cross = crossings(polys)
        if cross and not v.variable:  # seen in a rough polygon: look closely
            fine = polygons(v, name, FINE)
            cross = crossings(fine, most=6)
            cut = [c for c in cross if cuts(fine, c)]
        elif cross:
            fine = polygons(v, name, FINE)
            cut = [c for c in crossings(fine, most=40) if cuts(fine, c)]
            cross = []  # overlapping parts are how variable fonts are drawn
        else:
            cut = []
        boxes = [box(p) if p else None for p in polys] if len(polys) > 1 else [None]
        one = {"hidden": hidden(polys, boxes), "doubled": doubled(polys, boxes), "specks": specks(polys, small, boxes), "cross": cross, "cuts": cut} \
            if len(polys) > 1 else {"hidden": [], "doubled": [], "specks": [], "cross": cross, "cuts": cut}
        if any(one.values()):
            found[name] = one
    if v.variable and found:
        _everywhere(v, found, small)
    return {"glyphs": {n: f for n, f in found.items() if any(f.values())}, "looked": len(order), "of": len(v.glyph_order)}


def _everywhere(v, found, small):
    """In a variable font a contour counts as hidden, doubled or a speck only when it is so at every end of every axis."""
    for name, one in found.items():
        if v.facts.get("outline") == "glyf" and v.font["glyf"][name].isComposite():
            continue
        for location in ends(v):
            if not (one["hidden"] or one["doubled"] or one["specks"]):
                break
            polys = at_location(v, name, location)
            for kind, now in (("hidden", dict(hidden(polys))), ("doubled", dict(doubled(polys))), ("specks", dict.fromkeys(specks(polys, small)))):
                one[kind] = [x for x in one[kind] if (x[0] if isinstance(x, tuple) else x) in now]
