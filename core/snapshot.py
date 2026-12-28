"""A build measured so that another build can be compared with it (core/changes.py).

For every style: names, metrics, axes, and for every glyph its codes, advance width, a hash of the outline, its box and
its area; kerning as the value each pair of glyphs really gets, substitutions, places of marks. Saved as a file
(*.fontqa.json) it stands for the build when the fonts themselves are not kept. No outlines are in it: with a snapshot a
glyph is known to have been redrawn, the drawings laid over each other need the old font.
"""

import datetime
import hashlib
import struct

from fontTools.pens.areaPen import AreaPen
from fontTools.pens.recordingPen import DecomposingRecordingPen

from . import bench
from .checks.layout import _lookups

SCHEMA = "fontqa/build 1"
KINDS = ("CFF", "glyf")          # when a style comes in both, the first that both builds have is compared
CONTAINERS = ("OTF", "TTF", "UFO", "WOFF", "WOFF2")
EPOCH = datetime.datetime(1904, 1, 1)
END_GLYPHS = 40_000              # glyphs × ends of axes measured in a variable font


class SnapshotError(ValueError):
    pass


# ------------------------------------------------------------------ styles of a build

def kind(facts):
    return "glyf" if facts.get("outline") == "glyf" else "CFF"


def label(facts):
    style = facts.get("style") or {}
    return (f"{style.get('family') or '?'} {style.get('subfamily') or '?'}" + (" (variable)" if facts.get("variation") else "")
            + (" (source)" if facts.get("format") == "UFO" else ""))


def styles(all_facts):
    """[{"label", "facts": {kind of outlines: facts}}]: the web copies of a style stand behind its desktop font."""
    found = {}
    for f in sorted((f for f in all_facts if not f.get("error")), key=lambda f: (CONTAINERS.index(f["format"]) if f["format"] in CONTAINERS else 9, f["path"])):
        found.setdefault(label(f), {}).setdefault(kind(f), f)
    return [{"label": k, "facts": v} for k, v in sorted(found.items())]


# ------------------------------------------------------------------ one font

def contours(glyph_set, name):
    """[[(operation, points…)…]…]: every contour as segments that know where they begin, components drawn out."""
    pen = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(pen)
    out, segments, first, at = [], [], None, None
    for op, args in pen.value:
        if op == "moveTo":
            segments, first, at = [], args[0], args[0]
        elif op in ("closePath", "endPath"):
            if op == "closePath" and first is not None and at != first:
                segments.append(("lineTo", at, first))
            if segments:
                out.append(segments)
            segments, first, at = [], None, None
        elif args[-1] is None:  # a TrueType contour without points on the curve
            segments.append((op, *args[:-1]))
        elif not (op == "lineTo" and args[0] == at):  # a line of no length is no change of the shape
            segments.append((op, at, *args))
            at = args[-1]
    return out


def turned(contour):
    """The contour in whole units from its lowest segment on: an export may begin it at another point."""
    whole = [(s[0], *((round(x), round(y)) for x, y in s[1:])) for s in contour]
    k = min(range(len(whole)), key=lambda i: (whole[i][1:], whole[i][0]))
    return whole[k:] + whole[:k]


def _shape(glyph_set, name):
    """(hash, box, area) of a drawing; ("", None, 0) of an empty one."""
    drawn = contours(glyph_set, name)
    if not drawn:
        return "", None, 0
    pts = [p for c in drawn for s in c for p in s[1:]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    pen = AreaPen()
    for c in drawn:
        if c[0][0] == "qCurveTo" and c[-1][-1] != c[0][1]:
            pen.qCurveTo(*c[0][1:], None)
            continue
        pen.moveTo(c[0][1])
        for s in c:
            getattr(pen, s[0])(*s[2:])
        pen.closePath()
    digest = hashlib.blake2b(repr(sorted(map(turned, drawn))).encode(), digest_size=8).hexdigest()
    return digest, [round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))], round(abs(pen.value))


BYTES = "="                      # a drawing known by its bytes only: no box, no area, equal to another one of the same bytes
KEEP = 0x18CF                    # flags of a component that move or turn it; not hinting, metrics, overlap, "more follow"


def _bytes(view):
    """{glyph: digest of the bytes that draw it} of a TrueType font, read without unpacking a point.

    Equal digests mean equal drawings; unequal ones mean nothing yet, a drawing can be written in several ways.
    Hinting and the box in the header are left out.
    """
    font = view.font
    data, loca, order, bearings = font.reader["glyf"], font["loca"], view.glyph_order, font["hmtx"].metrics
    made = {}

    def drawing(i):
        if i not in made:
            made[i] = b""
            raw = data[loca[i]:loca[i + 1]] if i + 1 < len(loca) else b""
            count = struct.unpack_from(">h", raw)[0] if raw else 0
            if count > 0:
                cut = 10 + 2 * count
                hints = struct.unpack_from(">H", raw, cut)[0]
                made[i] = raw[:2] + raw[10:cut] + raw[cut + 2 + hints:].rstrip(b"\0")  # padding: the flags say how much belongs to the glyph
            elif count < 0:
                at, parts, more = 10, [b"parts"], True
                while more:
                    flags, part = struct.unpack_from(">HH", raw, at)
                    size = 4 + (4 if flags & 1 else 2) + (2 if flags & 8 else 4 if flags & 0x40 else 8 if flags & 0x80 else 0)
                    inner = drawing(part)
                    parts += [struct.pack(">HI", flags & KEEP, len(inner)), raw[at + 4:at + size], inner]
                    at, more = at + size, flags & 0x20
                made[i] = b"".join(parts)
        return made[i]
    out = {}
    for i, name in enumerate(order):
        raw = drawing(i)
        shift = bearings[name][1] - struct.unpack_from(">h", data, loca[i] + 2)[0] if raw else 0  # the side bearing puts it in its place
        out[name] = BYTES + hashlib.blake2b(raw + b"%d" % shift, digest_size=8).hexdigest()
    return out


def shared(one, two):
    """({glyph: digest}, {glyph: digest}): glyphs of two TrueType fonts whose drawing stands in both, byte for byte."""
    if not all(v.fmt in ("TTF", "WOFF") and "glyf" in v.font for v in (one, two)):
        return {}, {}
    try:
        a, b = _bytes(one), _bytes(two)
    except Exception:  # a damaged table: the slow way says what it can
        return {}, {}
    both = set(a.values()) & set(b.values())
    return {n: d for n, d in a.items() if d in both}, {n: d for n, d in b.items() if d in both}


def full(view, record, name):
    """The entry of a glyph with its drawing measured, when only its bytes were looked at so far."""
    entry = record["glyphs"][name]
    if view and entry[2].startswith(BYTES):
        entry[2:] = _shape(view.glyph_set, name)
    return entry


def ends(facts):
    """{name of the place: location}: every axis at each of its ends, the others at their defaults."""
    axes = (facts.get("variation") or {}).get("axes", [])
    home = {a["tag"]: a["default"] for a in axes}
    return {f"{a['tag']} {a[side]:g}": {**home, a["tag"]: a[side]} for a in axes for side in ("min", "max") if a[side] != a["default"]}


def _raw(view, *tags):
    """The bytes of some tables; two builds mostly share a good part of them."""
    return [view.font.reader[t] if t in view.font.reader else None for t in tags]


def measure(view, tick=None, like=None, known=None):
    """Everything about one font that the comparison looks at. `tick(share)` is called while the glyphs are read.

    `like`: (view, record) of the other build. What comes of the same bytes there is taken from the record.
    `known`: drawings the other build has too (`shared`); they are not measured, `full` does it when it is needed.
    """
    if view.fmt == "WOFF2":
        like = None
    same = lambda *tags: bool(like) and like[0].fmt != "WOFF2" and like[0].glyph_order == view.glyph_order and _raw(view, *tags) == _raw(like[0], *tags)
    facts, gs = view.facts, view.glyph_set
    codes = {}
    for cp, name in sorted(view.cmap.items()):
        codes.setdefault(name, []).append(cp)
    order, widths = view.glyph_order, view.widths
    places = ends(facts)
    skipped = bool(places) and len(order) * len(places) > END_GLYPHS
    drawn = same("glyf", "loca", "CFF ", "CFF2", "hmtx", "cmap", "fvar", "avar", "gvar", "HVAR")
    glyphs, known = like[1]["glyphs"] if drawn else {}, known or {}
    for n, name in enumerate(() if drawn else order):
        if tick and n % 500 == 0:
            tick(n / len(order))
        glyphs[name] = [codes.get(name, []), widths.get(name, 0), *((known[name], None, 0) if name in known else _shape(gs, name))]
    at_ends = like[1]["ends"] if drawn else {}
    for place, location in ({} if skipped or drawn else places).items():
        there = view.font.getGlyphSet(location=location)
        found = {}
        for name in order:
            shape = _shape(there, name)
            found[name] = [round(there[name].width), shape[0]]
        at_ends[place] = found
    f = bench._Font(view.path, facts)
    f.view = view
    placed, replaced = same("GPOS", "kern"), same("GSUB")
    variation = facts.get("variation") or {}
    return {
        "path": facts["path"], "format": facts["format"], "kind": kind(facts), "sha256": (facts.get("source") or facts)["sha256"],
        "names": facts["names"]["windows"], "style": facts["style"], "metrics": facts["metrics"],
        "axes": variation.get("axes", []), "instances": variation.get("instances", []),
        "features": sorted({t for table in (facts.get("layout") or {}).values() if isinstance(table, dict) for t in table.get("features", [])}),
        "glyphs": glyphs, "ends": at_ends, "ends_skipped": skipped,
        "kerning": like[1]["kerning"] if placed else kerning(f), "marks": like[1]["marks"] if placed else _marks(f),
        "substitutions": like[1]["substitutions"] if replaced else _substitutions(f),
    }


def kerning(f):
    """The value every pair gets, whatever rules it comes from: {"left": [[glyphs]], "right": [[glyphs]], "cells": [[left, right, value]]}.

    Glyphs that kern alike on one side stand together, so class kerning stays small and two builds that say the same
    thing with other classes or lookups come out the same. Contextual kerning is not in it.
    """
    rows = {}  # {glyph: value} as a key -> left glyphs
    font = f.font
    if bench._has_kern(f):
        table = font["GPOS"].table
        lookups = _lookups(table)
        wanted = sorted({i for r in table.FeatureList.FeatureRecord if r.FeatureTag == "kern" for i in r.Feature.LookupListIndex})
        chain = [[_reader(st, f.view.glyph_order) for st in lookups[i][1]] for i in wanted if lookups[i][0] == 2]
        made = {}
        for left in sorted({g for subs in chain for covered, _, _ in subs for g in covered}):
            sign = tuple(tuple(covered[left] if left in covered else None for covered, _, _ in subs) for subs in chain)
            if sign not in made:
                total = {}
                for subs, keys in zip(chain, sign):
                    row = {}
                    for (_, pairs, final), key in zip(subs, keys):
                        if key is None:
                            continue
                        for b, v in pairs(key).items():
                            row.setdefault(b, v)
                        if final:  # a class subtable answers for every glyph that follows
                            break
                    for b, v in row.items():
                        total[b] = total.get(b, 0) + v
                made[sign] = tuple(sorted((b, v) for b, v in total.items() if v))
            if made[sign]:
                rows.setdefault(made[sign], []).append(left)
    elif "kern" in font:
        pairs = {}
        for t in font["kern"].kernTables:
            for (a, b), v in getattr(t, "kernTable", {}).items():
                if v:
                    pairs.setdefault(a, {}).setdefault(b, v)
        for a, row in sorted(pairs.items()):
            rows.setdefault(tuple(sorted(row.items())), []).append(a)
    columns = {}
    for n, row in enumerate(rows):
        for b, v in row:
            columns.setdefault(b, []).append((n, v))
    right = {}
    for b in sorted(columns):
        right.setdefault(tuple(columns[b]), []).append(b)
    return {"left": list(rows.values()), "right": list(right.values()),
            "cells": sorted([n, k, v] for k, column in enumerate(right) for n, v in column)}


def _reader(st, order):
    """(covered glyph -> key of its row, key -> {second glyph: value}, whether the row answers for all glyphs)."""
    if st.Format == 1:
        sets = [{r.SecondGlyph: bench._advance(r.Value1) for r in s.PairValueRecord} for s in st.PairSet]
        same = {}
        keys = [same.setdefault(tuple(sorted(s.items())), n) for n, s in enumerate(sets)]
        return dict(zip(st.Coverage.glyphs, keys)), sets.__getitem__, False
    one, two = st.ClassDef1.classDefs, st.ClassDef2.classDefs
    members = {}
    for g in order:
        members.setdefault(two.get(g, 0), []).append(g)
    made = {}

    def pairs(c1):
        if c1 not in made:
            made[c1] = {g: v for c2, rec in enumerate(st.Class1Record[c1].Class2Record) if (v := bench._advance(rec.Value1)) for g in members.get(c2, ())}
        return made[c1]
    return {g: one.get(g, 0) for g in st.Coverage.glyphs}, pairs, True


def _substitutions(f):
    out = {}
    for tag, how, ins, outs, _ in bench._substitutions(f):
        out.setdefault(tag, []).append([" ".join(ins), " ".join(outs), how == "choice"])
    return {tag: sorted(rows) for tag, rows in out.items()}


def _marks(f):
    """[[{mark: anchor}, {glyph it sits on: anchor}]…] in the order of the lookups."""
    out = []
    if "GPOS" not in f.font:
        return out
    for ltype, subs in _lookups(f.font["GPOS"].table):
        for st in subs if ltype in (4, 6) else ():
            marks, bases = (st.MarkCoverage, st.BaseCoverage) if ltype == 4 else (st.Mark1Coverage, st.Mark2Coverage)
            records = (st.MarkArray if ltype == 4 else st.Mark1Array).MarkRecord
            places = [r.BaseAnchor for r in st.BaseArray.BaseRecord] if ltype == 4 else [r.Mark2Anchor for r in st.Mark2Array.Mark2Record]
            for k in range(st.ClassCount):
                sit = {g: [r.MarkAnchor.XCoordinate, r.MarkAnchor.YCoordinate] for g, r in zip(marks.glyphs, records) if r.Class == k}
                take = {g: [p[k].XCoordinate, p[k].YCoordinate] for g, p in zip(bases.glyphs, places) if p[k] is not None}
                if sit and take:
                    out.append([sit, take])
    return out


# ------------------------------------------------------------------ findings of the inspection

def findings(result, all_facts):
    """What the inspection of this build found, short: to tell new findings from old ones."""
    if not result:
        return None
    names = {f["path"]: label(f) for f in all_facts if not f.get("error")}
    return {"level": result["level"], "core": result["environment"]["core"],
            "scope": (result.get("scope") or {}).get("preset") or (result.get("scope") or {}).get("selection"),
            "list": [{"check": i["check"], "title": i["title"], "summary": i["summary"], "action": i["action"], "severity": i["severity"], "settled": i["settled"],
                      "styles": sorted({names.get(p, p) for p in i["files"]})} for i in result["issues"]]}


# ------------------------------------------------------------------ the file

def made(all_facts):
    """When the build was made, by the newest file in it ('2026-12-28 14:05', the clock of the program that wrote it)."""
    stamps = [f["modified"] for f in all_facts if f.get("modified")]
    try:
        return (EPOCH + datetime.timedelta(seconds=max(stamps))).strftime("%Y-%m-%d %H:%M") if stamps else None
    except OverflowError:
        return None


def take(views, result=None, progress=None, measured=None):
    """The build as one JSON object. `views`: FontViews; `result`: its inspection, when there was one; `measured`: measures a view when not `measure`."""
    from . import VERSION
    by_path = {v.rel: v for v in views}
    facts = [v.facts for v in views]
    todo = [(s["label"], k, f) for s in styles(facts) for k, f in s["facts"].items()]
    out = []
    for n, (name, _, f) in enumerate(todo):
        view = by_path[f["path"]]
        if progress:
            progress(n, len(todo), f["path"])
        out.append({"label": name, **(measured or measure)(view)})
        view.release()
    return {"schema": SCHEMA, "core": VERSION, "made": made(facts), "files": sorted(f["path"] for f in facts), "styles": out, "findings": findings(result, facts)}


def check(data):
    """The snapshot, if it is one this version can read; SnapshotError says why not."""
    if not isinstance(data, dict) or not str(data.get("schema", "")).startswith("fontqa/build"):
        raise SnapshotError("this file is not a build snapshot")
    if data["schema"] != SCHEMA:
        raise SnapshotError(f"the snapshot was saved by another version of Font QA ({data.get('core', '?')}); take it again from the fonts")
    return data
