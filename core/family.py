"""The styles of one family held against each other.

A threshold knows what is unusual in fonts at large; the family knows what is unusual in this one. A pair kerned in seven
weights and not in the eighth is a loss whatever its value, and a letter with the very outline of the Regular does not belong
in the Bold. This module lines the styles up and measures what they are compared by; the checks are in checks/siblings.py.
"""

import unicodedata

LATIN = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÆŒØÐÞŁĐæœøðþłđßıȷ"
CYRILLIC = "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдежзийклмнопрстуфхцчшщъыьэюяҐЄІЇЎЂЃЅЈЉЊЋЌЏґєіїўђѓѕјљњћќџ"
GREEK = "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩαβγδεζηθικλμνξοπρςστυφχψω"
OTHERS = "0123456789.,:;!?…·•*/\\|()[]{}'\"‘’‚“”„‹›«»-–—_&@%$€£¥#+=<>§¶©®™°"
KERNED = LATIN + CYRILLIC + GREEK + OTHERS
SCRIPT = {**dict.fromkeys(LATIN, "latin"), **dict.fromkeys(CYRILLIC, "cyrillic"), **dict.fromkeys(GREEK, "greek")}
HEAVY = "&@§¶©®™€$£¥?!%"          # signs that get heavier with the letters
FORMULA = set("ℓπµμΩ\u2126∂℮ªº¹²³ƒ∆Δ∏∑§¶©®™")  # signs and letters of formulas and old encodings: one drawing in all weights is common


def slanted(v):
    return v.italic or bool(v.style.get("italic_angle"))


def weight(v):
    return v.style.get("weight_class") or 400


def width(v):
    return v.style.get("width_class") or 5


class Rung:
    """One style of a row: its name and the files that hold it (a style can come as OTF and as TTF)."""

    def __init__(self, label, views):
        self.label, self.views = label, views
        self.weight, self.slanted, self.width = weight(views[0]), slanted(views[0]), width(views[0])

    @property
    def files(self):
        return [v.rel for v in self.views]


class Row(list):
    """Styles to compare with each other, from light to heavy. `judged`: those the row may say something about.
    `mixed`: slopes and widths stand together, so the order says nothing about the weight."""

    def __init__(self, rungs, mixed=False, judged=None):
        super().__init__(rungs)
        self.mixed, self.judged = mixed, set(judged if judged is not None else (r.label for r in rungs))


def rungs(views):
    by = {}
    for v in sorted(views, key=lambda v: (weight(v), v.rel)):
        by.setdefault((v.subfamily, width(v), slanted(v)), []).append(v)
    names = [k[0] for k in by]
    return [Rung(k[0] if names.count(k[0]) == 1 else f"{k[0]} (width {k[1]}{', slanted' if k[2] else ''})", vs) for k, vs in by.items()]


def ladders(group):
    """The rows of styles to compare within: one slope and one width, from light to heavy.

    A row of one or two styles says little. When the family has more, the styles of such rows are held against the whole
    family (the usual Regular, Italic, Bold, Bold Italic): it shows what every style has, not how it changes with the weight.
    """
    rows = {}
    for v in group:
        if not v.variable:
            rows.setdefault((slanted(v), width(v)), []).append(v)
    everyone = rungs([v for vs in rows.values() for v in vs])
    out, small = [], []
    for (slope, wide), _ in sorted(rows.items()):
        row = [r for r in everyone if (r.slanted, r.width) == (slope, wide)]
        out.append(Row(row)) if len(row) > 2 else small.extend(row)
    if small and len(everyone) > 2:
        out.append(Row(everyone, mixed=True, judged=[r.label for r in small]))
    return out


# ------------------------------------------------------------------ kerning

def kern_map(v):
    """{pair of characters: value in thousandths of the em} for the characters people type; pairs of two scripts are left out."""
    return v.shared("kern map", lambda: _kern_map(v), "GPOS", "kern")


def _kern_map(v):
    k = 1000 / (v.facts["metrics"]["upm"] or 1000)
    chars = [(c, v.cmap[ord(c)]) for c in dict.fromkeys(KERNED) if ord(c) in v.cmap]
    values = _pair_values(v, {g for _, g in chars})
    out = {}
    for a, left in chars:
        row = values.get(left)
        if not row:
            continue
        sa = SCRIPT.get(a)
        for b, right in chars:
            x = row.get(right)
            if x and not (sa and SCRIPT.get(b) and SCRIPT[b] != sa):
                out[a + b] = x * k
    return out


def _pair_values(v, wanted):
    """{left glyph: {right glyph: value}} among the wanted glyphs, as programs apply it: in every lookup the first subtable
    that answers has the word, and lookups add up."""
    from .bench import _advance
    from .checks.layout import _feature_lookups, _lookups
    font, out = v.font, {}
    if "GPOS" in font:
        table = font["GPOS"].table
        lookups = _lookups(table)
        for i in sorted(_feature_lookups(table, "kern")):
            kind, subs = lookups[i]
            if kind != 2:
                continue
            open_ = {g: {} for g in wanted}  # glyph -> values so far; a class subtable closes it
            for st in subs:
                covered = [g for g in st.Coverage.glyphs if g in open_]
                if st.Format == 1:
                    sets = dict(zip(st.Coverage.glyphs, st.PairSet)) if covered else {}
                    for g in covered:
                        for r in sets[g].PairValueRecord:
                            if r.SecondGlyph in wanted:
                                open_[g].setdefault(r.SecondGlyph, _advance(r.Value1))
                elif covered:
                    one, two = st.ClassDef1.classDefs, st.ClassDef2.classDefs
                    second = [(b, two.get(b, 0)) for b in wanted]
                    rows = {}
                    for g in covered:
                        c = one.get(g, 0)
                        if c not in rows:
                            record = st.Class1Record[c].Class2Record
                            rows[c] = {b: x for b, n in second if (x := _advance(record[n].Value1))}
                        row = open_.pop(g)
                        for b, x in rows[c].items():
                            row.setdefault(b, x)
                        for b, x in row.items():
                            if x:
                                mine = out.setdefault(g, {})
                                mine[b] = mine.get(b, 0) + x
            for g, row in open_.items():
                for b, x in row.items():
                    if x:
                        mine = out.setdefault(g, {})
                        mine[b] = mine.get(b, 0) + x
    if not out and "kern" in font:
        for t in font["kern"].kernTables:
            for (a, b), x in getattr(t, "kernTable", {}).items():
                if x and a in wanted and b in wanted:
                    out.setdefault(a, {}).setdefault(b, x)
    return out


# ------------------------------------------------------------------ drawings

def drawings(v):
    """{character code: digest of its drawing} for letters, figures and the signs that change with the weight."""
    return v.shared("drawings", lambda: _drawings(v), "cmap")


def _changes(cp):
    c = unicodedata.category(chr(cp))
    return c[0] in "LN" and c != "Lm" or chr(cp) in HEAVY


def _drawings(v):
    codes = [cp for cp in v.cmap if _changes(cp)]
    if len(codes) > 3000:
        if v.fmt in ("TTF", "WOFF") and "glyf" in v.font:  # thousands of ideographs: their bytes are enough, nothing is unpacked
            from .snapshot import _bytes
            made, count = _bytes(v), v.font["glyf"]
            return {cp: made[v.cmap[cp]] for cp in codes if count[v.cmap[cp]].numberOfContours}
        codes = [cp for cp in codes if cp < 0x2300]  # drawn one by one: the letters and signs of European text are enough to notice
    return {cp: d for cp in codes if (d := digest(v, v.cmap[cp]))}


def digest(v, name):
    """A number for the drawing of a glyph: equal for equal outlines, wherever a contour starts and whatever its place in the
    glyph; 0 for an empty glyph. Good for comparing within one run only."""
    return v._memo(("digest", name), lambda: _glyf_digest(v.font["glyf"], name) if v.facts.get("outline") == "glyf" else _pen_digest(v, name))


def _glyf_digest(glyf, name):
    g = glyf[name]
    if not g.numberOfContours:
        return 0
    coords, ends, flags = g.getCoordinates(glyf)
    total, start = 0, 0
    for end in ends:
        points = [(round(coords[i][0]), round(coords[i][1]), flags[i] & 1) for i in range(start, end + 1)]
        start = end + 1
        total += sum(map(hash, zip(points, points[1:] + points[:1])))
    return total & 0xFFFFFFFFFFFFFFFF


OPS = {"lineTo": 1, "curveTo": 2, "qCurveTo": 3}


def _pen_digest(v, name):
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    pen = DecomposingRecordingPen(v.glyph_set)
    v.glyph_set[name].draw(pen)
    total, first, at = 0, None, None
    whole = lambda p: (round(p[0]), round(p[1]))
    for op, args in pen.value:
        if op == "moveTo":
            first = at = whole(args[0])
        elif op in OPS and args[-1] is not None:
            points = tuple(map(whole, args))
            if op != "lineTo" or points[0] != at:
                total += hash((OPS[op], at, points))
            at = points[-1]
        elif op in OPS:
            total += hash((4, tuple(map(whole, args[:-1]))))
        elif op == "closePath" and at != first:
            total += hash((1, at, (first,)))
            at = first
    return total & 0xFFFFFFFFFFFFFFFF
