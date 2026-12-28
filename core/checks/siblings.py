"""One style against the others of its family (categories C, D and F).

What the family agrees on is the measure: nothing here knows how much kerning is right, only that seven weights kern a pair
and the eighth does not. A value that grows or fades with the weight is a design, so neighbours in weight count, and a style
is only judged when at least two others say the same.
"""

import statistics
from collections import Counter

from . import Hit, NotAsked, check, static
from .. import family, limits
from ..figures import CANDIDATES, side
from ..fontview import glyph_label

CLEAR = 40           # thousandths of the em every other style must have for the loss of a pair to be beyond doubt; from which on it is a loss, core/limits.py says
NOTHING = 5          # what still counts as no kerning


def _fonts(v):
    return v.fmt in ("OTF", "TTF", "WOFF", "WOFF2", "UFO") and static(v)


def _names(items, most=6):
    return ", ".join(items[:most]) + (f" and {len(items) - most} more" if len(items) > most else "")


def _rows(group):
    """The rows of styles to compare; fewer than three styles agree on nothing."""
    rows = family.ladders(group)
    if not rows:
        raise NotAsked
    return rows


# ------------------------------------------------------------------ kerning

def odd_pairs(row):
    """{style: [(kind, pair, its value, {style: value of the others})]} that the rest of the row contradicts."""
    maps = [family.kern_map(r.views[0]) for r in row]
    has = [r.views[0].cmap for r in row]
    kerned, out = limits.of(row[0].views[0], "layout.kern_family"), {}
    for pair in sorted(set().union(*maps)):
        there = [n for n, cmap in enumerate(has) if maps[n] and all(ord(c) in cmap for c in pair)]
        if len(there) < 3:
            continue
        values = [maps[n].get(pair, 0) for n in there]
        for i, x in enumerate(values):
            others = values[:i] + values[i + 1:]
            sign, most = 1 if others[0] > 0 else -1, max(map(abs, others))
            gap, step, inside = _jump(values, i, row.mixed)
            if min(o * sign for o in others) >= kerned and x * sign <= NOTHING and (row.mixed or inside and gap >= kerned or gap > 2 * step or abs(x) > 40):
                kind = "lost"
            elif most >= 10 and abs(x) >= max(most + 80, 2.5 * most) and min(o * x for o in others) >= 0 and (row.mixed or inside or gap > 2 * step):
                kind = "far"
            else:
                continue
            if row[there[i]].label in row.judged:
                out.setdefault(row[there[i]].label, []).append((kind, pair, x, {row[n].label: v for n, v in zip(there, values) if n != there[i]}))
    return out


def _jump(values, i, mixed):
    """(distance to the nearer neighbour, largest step among the others, whether it has neighbours on both sides): kerning
    that fades step by step towards one end of the row is a design."""
    if mixed:
        return 0, 0, False
    others = values[:i] + values[i + 1:]
    near = [values[j] for j in (i - 1, i + 1) if 0 <= j < len(values)]
    return min(abs(values[i] - n) for n in near), max([abs(a - b) for a, b in zip(others, others[1:])] + [0]), len(near) == 2


@check(id="layout.kern_family", category="D", scope="family", applies=_fonts, prepare=family.kern_map,
       confirm=lambda vs: f"kerning of {len({v.label() for v in vs})} styles held against each other",
       title="Kerning agrees across the family",
       classification="OpenType layout / GPOS kern / One style against the others",
       what="a pair that every other style kerns the same way is not left without kerning, kerned the other way or several times more in one style",
       basis="Kerning is copied from style to style or interpolated; a pair that all neighbours have and one style lacks was lost on "
             "the way. Values that grow or fade step by step with the weight are left alone.",
       fix="Look at the listed pairs in the style named and in its neighbours, and set the value again (or check the kerning group the letter belongs to).",
       severity="medium", symptoms=("All applications: a gap or a collision in these pairs, in one style only",))
def kern_family(group):
    rows = _rows(group)
    if not any(family.kern_map(r.views[0]) for row in rows for r in row):
        raise NotAsked
    for row in rows:
        maps = {r.label: family.kern_map(r.views[0]) for r in row}
        kerned = [r for r in row if len(maps[r.label]) >= 20]
        for r in row:
            if not maps[r.label] and r.label in row.judged and len(kerned) >= max(2, 0.6 * len(row)):
                yield Hit(key="a style without kerning", files=r.files, measured="no kerning", expected=f"kerning, as in {_names([k.label for k in kerned], 3)}",
                          severity="high", summary=f"{r.label} has no kerning, the other styles do")
        for label, found in odd_pairs(row).items():
            r = next(r for r in row if r.label == label)
            for kind in ("lost", "far"):
                items = [f for f in found if f[0] == kind]
                if items:
                    yield _pairs_hit(row, r, kind, items)


def _pairs_hit(row, r, kind, items):
    v = r.views[0]
    unit = (v.facts["metrics"]["upm"] or 1000) / 1000
    shown = lambda x: f"{round(x * unit):+d}" if round(x * unit) else "0"
    items.sort(key=lambda f: (-abs(statistics.median(f[3].values()) - f[2]), f[1]))
    clear = [f for f in items if (min(map(abs, f[3].values())) >= CLEAR if kind == "lost" else abs(f[2]) >= 200)]
    at = next(n for n, other in enumerate(row) if other is r)
    beside = sorted((other for other in row if other is not r), key=lambda other: abs(row.index(other) - at))
    names = [tuple(v.cmap[ord(c)] for c in f[1]) for f in items]
    places = []
    for f in items[:CANDIDATES]:
        cells = [{"file": v.rel, "glyphs": [v.cmap[ord(c)] for c in f[1]], "kern": f[2] * unit, "odd": True, "note": shown(f[2])}]
        for other in [o for o in beside if o.label in f[3]][:2]:
            w = other.views[0]
            scale = (w.facts["metrics"]["upm"] or 1000) / 1000
            cells.append({"file": w.rel, "glyphs": [w.cmap[ord(c)] for c in f[1]], "kern": f[3][other.label] * scale, "note": f"{round(f[3][other.label] * scale):+d}"})
        places.append(side(cells))
    lost = kind == "lost"
    n = len(items)
    turned = sum(abs(f[2]) > NOTHING for f in items) if lost else 0  # a value of the opposite sign
    are = "are" if n != 1 else "is"
    said = f"{are} kerned several times more" if not lost else f"{are} kerned the other way" if turned == n else \
        f"{are} not kerned" if not turned else "are not kerned or kerned the other way"
    # one number for the key of a pair: what the others have, in the units of this font
    others = lambda f: ", ".join(f"{s} {shown(x)}" for s, x in list(f[3].items())[:4]) + (" …" if len(f[3]) > 4 else "")
    return Hit(key="pairs lost in one style" if lost else "pairs kerned much more in one style", files=r.files, measured=f"{n} pairs in {r.label}",
               expected="the kerning of the neighbouring styles", names=names, places=places,
               glyphs=[f"{r.label}: {f[1]} {shown(f[2])} ({others(f)})" for f in items],
               action=None if clear else "confirm", severity=None if clear else "low",
               summary=f"{n} pair{'s' if n != 1 else ''} the other styles kern {said} in {r.label}: {_names([f[1] for f in items], 5)}")


# ------------------------------------------------------------------ features

@check(id="layout.features_family", category="D", scope="family", applies=_fonts,
       title="Every style has the same features",
       classification="OpenType layout / Feature list / One style against the others",
       what="an OpenType feature that most styles have is in all of them",
       basis="Text with a feature switched on is set in several styles at once: in the one without it, capitals keep the low hyphen, "
             "figures stop aligning, fractions fall apart.",
       fix="Add the feature to the style named, or let the export generate features for every style.",
       severity="medium", symptoms=("All applications: a feature that works in one style has no effect in another",))
def features_family(group):
    have = lambda v: {t for table in (v.facts.get("layout") or {}).values() if isinstance(table, dict) for t in table.get("features", [])}
    for row in _rows(group):
        sets = {r.label: have(r.views[0]) for r in row}
        count = Counter(t for s in sets.values() for t in s)
        for r in row:
            if r.label not in row.judged:
                continue
            akin = [o for o in row if o is not r and (o.slanted, o.width) == (r.slanted, r.width)]
            lost = sorted(t for t, n in count.items() if t != "aalt" and t not in sets[r.label] and n >= 0.6 * len(row)
                          and any(t in sets[o.label] for o in akin))  # italics may have fewer of them
            if lost:
                yield Hit(key="features missing in one style", files=r.files, measured=f"{r.label}: no {', '.join(lost)}", expected="the features of the other styles",
                          summary=f"{r.label} lacks {len(lost)} feature{'s' if len(lost) != 1 else ''} the other styles have: {', '.join(lost)}")


# ------------------------------------------------------------------ drawings

def _shared_drawings(a, b, wanted=None):
    """(characters both styles have, those with one and the same drawing)."""
    one, two = family.drawings(a.views[0]), family.drawings(b.views[0])
    both = [cp for cp in one if cp in two and (wanted is None or wanted(cp))]
    return both, sorted(cp for cp in both if one[cp] == two[cp])


@check(id="outline.other_style", category="C", scope="family", applies=_fonts, prepare=family.drawings,
       confirm=lambda vs: f"{len({v.label() for v in vs})} styles, every letter drawn for its own",
       title="No glyph left over from another style",
       classification="Outlines / Family / Drawing of another style",
       what="letters, figures and common signs do not have the same outline, point for point, in two weights or in the upright and the italic",
       basis="A glyph that was not interpolated, or was pasted from the neighbouring master, keeps the old weight: it looks too light or "
             "too heavy in the line.",
       fix="Draw or interpolate the listed glyphs for the style they are in.", severity="medium",
       symptoms=("All applications: single letters look lighter, heavier or upright among the others",))
def other_style(group):
    rows = {}
    for r in family.rungs([v for v in group if not v.variable]):
        rows.setdefault((r.slanted, r.width), []).append(r)
    if sum(map(len, rows.values())) < 2:
        raise NotAsked
    for row in rows.values():
        for i, a in enumerate(row):
            for j, b in enumerate(row[i + 1:], i + 1):
                if a.weight != b.weight:
                    yield from _alike(a, b, "weight", row[i + 1:j])
    for (slanted, width), row in rows.items():
        if not slanted:
            for a in row:
                b = next((o for o in rows.get((True, width), []) if o.weight == a.weight), None)
                if b:
                    yield from _alike(a, b, "slope")


def _alike(a, b, by, between=()):
    """What two styles have alike. Of styles with others between them only what jumps over those: the rest is told of the neighbours."""
    import unicodedata
    # signs often stay upright in an italic, letters and figures do not
    both, same = _shared_drawings(a, b, None if by == "weight" else lambda cp: unicodedata.category(chr(cp)) in ("Lu", "Ll", "Nd"))
    if between:
        mine, others = family.drawings(a.views[0]), [family.drawings(r.views[0]) for r in between]
        same = [cp for cp in same if all(d.get(cp) != mine[cp] for d in others)]
    if len(both) < 10 or not same:
        return
    if len(same) >= 0.9 * len(both):
        yield Hit(key="two styles with one drawing", files=a.files + b.files, measured=f"{len(same)} of {len(both)} characters alike", expected="a drawing for each",
                  severity="high", summary=f"{a.label} and {b.label} have the same outlines")
        return
    if len(same) >= 0.15 * len(both):  # not a slip any more: part of the set does not change between these styles
        yield Hit(key="part of the set does not change", files=a.files + b.files, measured=f"{a.label} and {b.label}: {len(same)} of {len(both)} characters alike",
                  expected="a drawing for each", action="ok", severity="low", summary=f"{len(same)} characters look the same in {a.label} and {b.label}")
        return
    plain = [cp for cp in same if chr(cp) in family.FORMULA]
    names = [a.views[0].cmap[cp] for cp in same]
    va, vb = a.views[0], b.views[0]
    places = [side([{"file": vb.rel, "glyphs": [vb.cmap[cp]], "odd": True, "note": "the same outline"}, {"file": va.rel, "glyphs": [va.cmap[cp]], "note": "the same outline"},
                    *_letter(vb, a, b)]) for cp in same[:CANDIDATES]]
    yield Hit(key="glyphs with the drawing of another style", files=a.files + b.files, measured=f"{a.label} and {b.label}: {len(same)} of {len(both)} characters alike",
              expected="a drawing for each", glyphs=[f"{a.label} = {b.label}: {glyph_label(va, g)}" for g in names], names=names, places=places,
              action="confirm" if len(plain) == len(same) else None, severity="low" if len(plain) == len(same) else None,
              summary=f"{_names([chr(cp) for cp in same], 8)} {'has' if len(same) == 1 else 'have'} the same outline in {a.label} and {b.label}")


def _letter(v, a, b):
    """The n of both styles, to see what the difference between them should look like."""
    return [{"file": r.views[0].rel, "glyphs": [r.views[0].cmap[0x6E]], "note": "n, for comparison"} for r in (b, a) if 0x6E in r.views[0].cmap]


# ------------------------------------------------------------------ tables

PARTS = {"hinting": ("fpgm", "prep", "cvt "), "GSUB": ("GSUB",), "GPOS": ("GPOS",), "GDEF": ("GDEF",), "the legacy kern table": ("kern",), "gasp": ("gasp",),
         "meta": ("meta",), "STAT": ("STAT",), "BASE": ("BASE",), "vertical metrics": ("vhea", "vmtx")}


@check(id="tables.family_same", category="F", scope="family", applies=lambda v: static(v) and not v.is_source,
       title="Every style is built the same way",
       classification="Table values / Family / Tables and units",
       what="hinting, layout tables, the legacy kern table and units per em are the same in all styles of one format",
       basis="Styles exported in one go have the same tables. One that differs was exported at another time or with other settings: "
             "without hinting it looks rougher on Windows, without a layout table it loses kerning or features.",
       fix="Export the style named again with the settings of the others.", severity="low", action="confirm")
def tables_same(group):
    kinds = {}
    for v in group:
        kinds.setdefault((v.fmt, v.facts.get("outline")), []).append(v)
    if all(len(vs) < 3 for vs in kinds.values()):
        raise NotAsked
    for vs in kinds.values():
        if len(vs) < 3:
            continue
        for part, tags in PARTS.items():
            with_it = [v for v in vs if any(t in (v.facts.get("tables") or ()) for t in tags)]
            without = [v for v in vs if v not in with_it]
            for odd, said in ((without, f"no {part}"), (with_it, f"{part} only here")):
                if odd and len(odd) <= 0.34 * len(vs):
                    styles = _names([v.subfamily for v in odd], 4)
                    yield Hit(key=f"{part}: not in every style", files=[v.rel for v in odd], measured=f"{styles}: {said}", expected="as in the other styles",
                              summary=f"{styles} {'has' if len(odd) == 1 else 'have'} {'no ' if odd is without else ''}{part}, the other {len(vs) - len(odd)} styles {'have it' if odd is without else 'do not'}")
        units = Counter(v.facts["metrics"]["upm"] for v in vs)
        common, n = units.most_common(1)[0]
        odd = [v for v in vs if v.facts["metrics"]["upm"] != common]
        if odd and n >= 0.6 * len(vs):
            yield Hit(key="units per em differ", files=[v.rel for v in odd], measured=", ".join(sorted({f"{v.facts['metrics']['upm']} in {v.subfamily}" for v in odd})),
                      expected=f"{common}", summary=f"{_names([v.subfamily for v in odd], 4)}: another number of units per em than the other styles ({common})")
