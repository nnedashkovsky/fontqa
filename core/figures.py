"""Findings drawn on the glyph: which place is meant, not only which name.

A check says where it saw something (`Hit.places`, made with `place` and `row`), in font units and by glyph
name. The drawing happens here, once the findings are collected: only the few glyphs a report shows are drawn,
so a check over 28,000 ideographs costs what it did, and one font is opened once for all findings in it.

The figures are part of issues.json (outline as an SVG path, marks as numbers), so the terminal and the
browser produce the same ones and every report format can use them. Outlines weigh something: a finding gets at
most PER_ISSUE figures and a report at most BUDGET bytes of them. Every finding gets its first few before any
gets more. Names and numbers are never cut because of it.

Marks (y up, font units):
  {"at": [x, y], "r": radius of interest, "edge": ["x"|"y", value], "note"}   a point, with a close-up
  {"y": value, "name", "cut": 1|-1}    a horizontal line; `cut` shades what lies above (1) or below (-1) it
  {"adv": width}                       the advance width, as two vertical lines
  {"contour": path, "arrow": [x1, y1, x2, y2], "note"}   one contour, and the way it runs when that is the point
"""

import json
import math
import unicodedata

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen

from .fontview import glyph_label
from .kin import set_mark

PER_ISSUE = 12        # figures of one finding
FIRST = 4             # what every finding gets before any gets more
BUDGET = 300_000      # bytes of figures in one report
MARKS = 24            # marks on one glyph
CANDIDATES = 40       # places a check passes on: enough to choose from after repeated glyphs are left out
COPY_LIMIT = 3000     # glyphs in the text for Glyphs


def place(glyph, *marks, note="", twin=None, file=None):
    """One glyph with marks on it. `twin` is a second glyph drawn over it: a name, or {"file", "glyph", "location"}."""
    return {"kind": "glyph", "glyph": glyph, "marks": list(marks[:MARKS]), "more": max(0, len(marks) - MARKS),
            "note": note, "twin": twin, "file": file}


def row(glyphs, odd=(), note="", lines=None):
    """Glyphs side by side in their advance widths; the `odd` ones are pointed out. With `lines` the widths are not what it is about:
    they are left out, and lines are drawn through all glyphs at these heights (an empty list for none)."""
    return {"kind": "row", "glyphs": list(glyphs), "odd": set(odd), "note": note, "lines": lines, "file": None}


def side(cells, note=""):
    """The same glyphs in several styles, side by side; the first cell is the one the finding is about.

    A cell: {"file", "glyphs": names that stand together, "note"} and, when wanted, "kern" (moves the last glyph), "set" (the last glyph
    is a mark and stands where the anchors of the first one put it), "odd".
    """
    return {"kind": "side", "cells": [dict(c) for c in cells], "note": note, "file": None}


def attach(issues, by_rel):
    """Turn the `_places` and `_names` the aggregation left in every issue into `figures` and `copy`."""
    wanted = {}
    for n, issue in enumerate(issues):
        issue["figures"] = []
        issue["copy"] = _copy(issue.pop("_names"), by_rel)
        many = len({by_rel[rel].label() for rel in issue["files"] if rel in by_rel and by_rel[rel].ok}) > 1
        chosen, issue["figures_more"] = _choose(issue.pop("_places"))
        for k, (rel, p) in enumerate(chosen):
            if p["kind"] == "side":  # every cell is drawn from a file of its own
                for m, cell in enumerate(p["cells"]):
                    wanted.setdefault(cell.get("file") or rel, []).append((n, k, dict(cell, kind="cell", at=m, of=p), many))
            else:
                wanted.setdefault(p["file"] or rel, []).append((n, k, p, many))
    drawn, cells = {}, {}
    draw = {"row": lambda view, p: _row(view, p), "glyph": lambda view, p: _glyph(view, p, by_rel), "cell": _cell}
    for rel in sorted(wanted):
        view = by_rel.get(rel)
        if view is None or not view.ok:
            continue
        for n, k, p, many in wanted[rel]:
            try:
                fig = draw[p["kind"]](view, p)
            except Exception:  # an outline that cannot be drawn must not cost the finding
                fig = None
            if fig and p["kind"] == "cell":
                cells.setdefault((n, k), {"note": p["of"]["note"]})[p["at"]] = fig
            elif fig:
                fig["style"] = view.label() if many else ""
                drawn[n, k] = fig
        view.release()
    for at, found in cells.items():
        note = found.pop("note")
        if 0 in found and len(found) > 1:
            shown = [found[m] for m in sorted(found)]
            drawn[at] = {"kind": "side", "cells": shown, "note": note, "low": min(c["low"] for c in shown), "high": max(c["high"] for c in shown)}
    left = BUDGET
    for first, last in ((0, FIRST), (FIRST, PER_ISSUE)):
        for n, issue in enumerate(issues):
            for k in range(first, last):
                fig = drawn.get((n, k))
                size = len(json.dumps(fig, ensure_ascii=False)) if fig else 0
                if fig and size <= left:
                    left -= size
                    issue["figures"].append(fig)
                elif fig:
                    issue["figures_more"] = True


def _choose(places):
    """At most PER_ISSUE places: the first of every style, then the second of every style…; a glyph is shown once.
    Also tells whether some were left out."""
    out, seen, more = [], set(), False
    for rank in range(max((len(ps) for _, ps in places), default=0)):
        for rel, ps in places:
            if rank < len(ps):
                p = ps[rank]
                key = p["glyph"] if p["kind"] == "glyph" else tuple(p["glyphs"]) if p["kind"] == "row" else (*p["cells"][0]["glyphs"], p["cells"][0].get("file") or rel)
                if key not in seen:
                    seen.add(key)
                    if len(out) < PER_ISSUE:
                        out.append((rel, p))
                    else:
                        more = True
    return out, more


# ------------------------------------------------------------------ drawing

def _num(x):
    """A coordinate as short as it can be: whole units, one decimal for fractional outlines."""
    x = round(x, 1)
    return str(int(x)) if x == int(x) else str(x)


def _outline(glyph_set, name):
    """(SVG path, bounds) of a glyph with its components drawn out; ('', None) when it is empty."""
    rec = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(rec)
    path, box = SVGPathPen(None, ntos=_num), BoundsPen(None)
    rec.replay(path)
    rec.replay(box)
    return path.getCommands(), box.bounds


def contour_path(ops):
    """SVG path of one recorded contour (outline checks keep contours as pen operations)."""
    pen = SVGPathPen(None, ntos=_num)
    for op, args in ops:
        getattr(pen, op)(*args)
    pen.closePath()
    return pen.getCommands()


def _box(bounds):
    return [math.floor(bounds[0]), math.floor(bounds[1]), math.ceil(bounds[2]), math.ceil(bounds[3])] if bounds else None


def _join(a, b):
    if not a or not b:
        return a or b
    return [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]


def _glyph(view, p, by_rel):
    d, bounds = _outline(view.glyph_set, p["glyph"])
    box = _box(bounds)
    fig = {"kind": "glyph", "glyph": p["glyph"], "label": glyph_label(view, p["glyph"]), "d": d, "marks": p["marks"],
           "more": p["more"], "note": p["note"]}
    twin = p["twin"]
    if twin:
        if isinstance(twin, dict):
            other = by_rel[twin["file"]]
            glyph_set, name = other.font.getGlyphSet(location=twin["location"]), twin["glyph"]
            label = twin.get("label") or glyph_label(other, name)
        else:
            glyph_set, name, label = view.glyph_set, twin, glyph_label(view, twin)
        d2, bounds2 = _outline(glyph_set, name)
        box = _join(box, _box(bounds2))
        fig["twin"] = {"d": d2, "label": label}
    if box is None:
        return None
    fig["box"] = box
    return fig


def _row(view, p):
    items, box = [], None
    for name in p["glyphs"]:
        d, bounds = _outline(view.glyph_set, name)
        items.append({"glyph": name, "label": glyph_label(view, name), "d": d, "adv": view.widths[name], "odd": name in p["odd"]})
        box = _join(box, _box(bounds))
    m = view.facts["metrics"]
    height = m.get("cap_height") or round(0.7 * m["upm"])
    return {"kind": "row", "items": items, "note": p["note"], "box": _join(box, [0, 0, 0, height]), **({} if p["lines"] is None else {"lines": p["lines"]})}


def _cell(view, p, glyph_set=None):
    """One style of a `side` figure, in thousandths of the em: styles may differ in units. `glyph_set`: of a place on the axes."""
    k, glyph_set = 1000 / (view.facts["metrics"]["upm"] or 1000), glyph_set or view.glyph_set
    x, items, left, right, low, high = 0, [], 0, 0, 0, 0
    for n, name in enumerate(p["glyphs"]):
        d, bounds = _outline(glyph_set, name)
        if n and p.get("set"):
            at, y = set_mark(view, p["glyphs"][0], name)
        else:
            at, y = x + ((p.get("kern") or 0) if n and n == len(p["glyphs"]) - 1 else 0), 0
            x = at + glyph_set[name].width
        items.append({"d": d, "x": round(at * k, 1), **({"y": round(y * k, 1)} if y else {})})
        left, right = min(left, at), max(right, x)
        if bounds:  # an italic hangs over its width, a combining mark stands beside it altogether
            left, right = min(left, at + bounds[0]), max(right, at + bounds[2])
            low, high = min(low, bounds[1] + y), max(high, bounds[3] + y)
    return {"style": p.get("style") or view.subfamily, "label": " ".join(glyph_label(view, g) for g in p["glyphs"]), "note": p.get("note", ""), "odd": bool(p.get("odd")),
            "items": items, "k": round(k, 4), "left": round(left * k, 1), "width": round(max((right - left) * k, 1), 1), "low": round(low * k), "high": round(high * k)}


# ------------------------------------------------------------------ text for an Edit tab

def _copy(names, by_rel):
    """The glyphs as text to paste into an Edit tab of Glyphs (FontLab and RoboFont read it too).

    An encoded glyph goes in as its character: the names in a built font are often not those of the source
    (uni0410 against A-cy) or are missing altogether, while the character finds the glyph either way. The rest go
    in as /name, closed by a space. Glyphs that are found together (a kerning pair) stand together, a space after them.
    """
    out, seen, pairs = [], set(), False
    total = 0

    def token_of(view, name):
        cp = view.char_of(name) if view is not None and view.ok else None
        return chr(cp) if cp is not None and _types(cp) else f"/{name} "
    for rel, name in names:
        view = by_rel.get(rel)
        if isinstance(name, tuple):
            token, pairs = "".join(token_of(view, g) for g in name).strip() + " ", True
        else:
            token = token_of(view, name)
        if token in seen:
            continue
        seen.add(token)
        total += 1
        if len(out) < COPY_LIMIT:
            out.append(token)
    return {"text": "".join(out).strip(), "count": len(out), "total": total, "of": "pair" if pairs else "glyph"} if out else None


def _types(cp):
    """A character that survives being pasted: not a slash (it starts a name), a space, a mark or a control."""
    return cp != 0x2F and unicodedata.category(chr(cp))[0] in "LNPS" and not unicodedata.normalize("NFC", chr(cp)) != chr(cp)
