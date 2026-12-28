"""Letters and signs that belong together, measured in one font: an accent over its letter, a bracket and its partner,
Cyrillic А and Latin A, the round letters that end on one line.

A designer sees at once that one of them is not like the others; a threshold does not, because it cannot know what the others
look like. So nothing is judged here. The checks (checks/likeness.py) hold the numbers of one style against its own letters
and against the other styles of the family.

All lengths are in thousandths of the em. Everything is worked out while the font is open and stays with its FontView.
"""

import math
import statistics
import unicodedata

ABOVE = {*range(0x300, 0x30D), 0x30F, 0x311, 0x313, 0x314, 0x342}   # marks that stand free over the letter
DOTLESS = {"i": 0x131, "j": 0x237, "і": 0x131, "ј": 0x237}
APOSTROPHE = set("dLltďĽľť")                                        # their caron is an apostrophe beside the letter
OWN_BREVE = set("йЙўЎ")                                             # the Cyrillic breve may be another one, deeper or higher
PLAIN = {"above": "\u0301\u0300\u0308\u0307", "below": "\u0323\u0331\u0326\u0327"}   # the first one there stands for all marks of its side
MARKED = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzıАБВГДЕЖЗИКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдежзиклмнопрстуфхцчшщъыьэюяіІєЄ"
ENCODED = 0x2C00                                                    # letters and signs of European text lie below
MANY = 3000
TILES = 40                                                          # contours from which on a letter is a pattern


def of(v):
    """The font as numbers: {"boxes", "signs", "accents", "twins", "ready", "anchors", "looks"}; see the methods of _Reader."""
    return v.shared("kin", lambda: _Reader(v).all(), "cmap", "GPOS")


def digests(v, name):
    """The drawing of a glyph as a list to compare with another one's; None for a pattern of tiles."""
    cs = _Reader(v).contours(name)
    return None if cs is None else sorted(d for d, _ in cs)


def scale(v):
    return 1000 / (v.facts["metrics"]["upm"] or 1000)


# ------------------------------------------------------------------ what belongs together

PAIRS = ["()", "[]", "{}", "«»", "‹›", "<>", "≤≥", "⟨⟩"]
SIGNS = "+−=<>±≠≤≥×÷≈¬"
TWINS = list(zip("АВЕКМНОРСТХаеорсухіјѕЅЈІ" "ΑΒΕΖΗΙΚΜΝΟΡΤΧο", "ABEKMHOPCTXaeopcyxijsSJI" "ABEZHIKMNOPTXo"))
TWIN = dict(TWINS)
# letters that end on one line: (what they share, the letters, which edge: 1 bottom, 3 top). Left out are the edges a design may
# move: the tails of t and л, the points of M, N and W, the arm of К, the round head of ß, the ends of 6 and 9, a flat 3
ZONES = [
    ("round letters", "abcdeosuбеосэю", 1), ("round letters", "aceosаеосэю", 3), ("round capitals", "CGOSUОСЭЗ", 1), ("round capitals", "CGOQSОСЭЗ", 3),
    ("flat letters", "fhikmnrxzıвгикмнптхчшыьъяії", 1), ("flat letters", "vxyzвгимнптхчшыьъ", 3),
    ("flat capitals", "ABDEFHIKLPRTXYZАБВГЕИКНПРТХЧШЫЬЪЯ", 1), ("flat capitals", "BDEFHIKLPRTUVXYZБВГЕИНПРТХЦЧШЩЫЬЪЯ", 3),
    ("letters with an ascender", "bdhkl", 3), ("letters with a descender", "pqр", 1), ("round figures", "03568", 1), ("round figures", "0289", 3), ("flat figures", "1247", 1),
]


class _Reader:
    def __init__(self, v):
        self.v, self.k = v, scale(v)
        self.lean = math.tan(math.radians(v.style.get("italic_angle") or 0))
        self.kept = {}

    def all(self):
        accents = self.accents()
        ready, letters = self.anchors(accents)
        return {"boxes": self.boxes(), "signs": self.signs(), "accents": accents, "twins": self.twins(), "ready": ready, "anchors": letters, "looks": self.looks()}

    # -------------------------------------------------------------- outlines

    def contours(self, name):
        """[(digest, box)] of a glyph with its components drawn out, None for a pattern of tiles. The digest is the same wherever
        the contour stands and starts; the box is in font units."""
        if name not in self.kept:
            self.kept[name] = _glyf_contours(self.v.font["glyf"], name) if self.v.facts.get("outline") == "glyf" else _pen_contours(self.v, name)
        return self.kept[name]

    def box(self, name):
        """In font units; None for an empty glyph."""
        cs = self.contours(name)
        return self.v.bounds(name) if cs is None else _hull([b for _, b in cs]) if cs else None

    def boxes(self):
        """{character: (left, bottom, right, top)}"""
        wanted = {c for _, chars, _ in ZONES for c in chars} | {c for p in PAIRS for c in p}
        out = {}
        for c in sorted(wanted):
            name = self.v.cmap.get(ord(c))
            if name and (b := self.box(name)):
                out[c] = tuple(x * self.k for x in b)
        return out

    def looks(self):
        """{character: (contours, foot, top)}: enough to see that one style has another sign there."""
        glyf, out = self.v.font["glyf"] if self.v.facts.get("outline") == "glyf" else None, {}
        for cp, name in self.v.cmap.items():
            if cp < ENCODED and len(out) < MANY:
                if glyf is not None:
                    n, foot, top = _glyf_look(glyf, name)
                else:
                    n = sum(op == "moveTo" for op, _ in _ops(self.v, name))
                    _, foot, _, top = n and self.v.bounds(name) or (0, 0, 0, 0)
                if n:
                    out[chr(cp)] = n, foot * self.k, top * self.k
        return out

    def signs(self):
        """{sign of arithmetic: its width}"""
        return {c: self.v.widths[self.v.cmap[ord(c)]] * self.k for c in SIGNS if ord(c) in self.v.cmap}

    # -------------------------------------------------------------- accents

    def accents(self):
        """{accented letter: (base, mark, x, y, contours)}: x goes from the middle of the letter to the middle of the accent (the slant of an
        italic taken out), y from the top of the letter to the foot of the accent."""
        out = {}
        for cp, name in self.v.cmap.items():
            d = unicodedata.normalize("NFD", chr(cp)) if cp < 0x2000 else ""
            if len(d) != 2 or ord(d[1]) not in ABOVE:
                continue
            base = self.v.cmap.get(DOTLESS.get(d[0], ord(d[0])))
            found = self.over(name, base) if base and base != name else None
            if found:
                accent, shift, letter = found
                x0, y0, x1, _ = _hull(accent)
                middle = (x0 + x1) / 2 + self.lean * (y0 - letter[1]) - shift - (letter[0] + letter[2]) / 2
                out[chr(cp)] = (d[0], d[1], middle * self.k, (y0 - letter[3]) * self.k, len(accent))
        return out

    def over(self, name, base):
        """(boxes of the contours that are not the letter, how far the letter was moved, its box) or None when the letter is not there
        as it is alone: an accent that has grown together with it cannot be told apart."""
        mine, alone = self.contours(name), self.contours(base)
        if not alone or not mine or len(mine) < len(alone):
            return None
        key, b = max(alone, key=lambda c: (c[1][2] - c[1][0]) * (c[1][3] - c[1][1]))
        for k, m in mine:
            if k == key and abs(m[1] - b[1]) <= 1:
                shift = m[0] - b[0]
                rest = [(d, (x[0] - shift, *x[1:])) for d, x in mine]
                for want, w in alone:
                    hit = next((r for r in rest if r[0] == want and abs(r[1][0] - w[0]) <= 1 and abs(r[1][1] - w[1]) <= 1), None)
                    if hit is None:
                        break
                    rest.remove(hit)
                else:
                    return ([(x[0] + shift, *x[1:]) for _, x in rest], shift, self.box(base)) if rest else None
        return None

    # -------------------------------------------------------------- twins

    def twins(self):
        """{letter of another script: (its Latin twin, whether their contours are the same, the differences of left, bottom, right, top and
        width)}; None for the differences when there are none."""
        out, widths, cmap = {}, self.v.widths, self.v.cmap
        for a, b in TWINS:
            one, two = cmap.get(ord(a)), cmap.get(ord(b))
            if not one or not two:
                continue
            if one == two:
                out[a] = b, True, None
                continue
            x, y = self.contours(one), self.contours(two)
            if not x or not y:
                continue
            wide = widths.get(one, 0) - widths.get(two, 0)
            p, q = self.box(one), self.box(two)
            same = sorted(d for d, _ in x) == sorted(d for d, _ in y)
            out[a] = b, same, None if same and wide == 0 and p == q else (*((s - t) * self.k for s, t in zip(p, q)), wide * self.k)
        return out

    # -------------------------------------------------------------- anchors

    def anchors(self, accents):
        """({accented letter: (x, y)}, {letter + mark: (x, y)}): how far from its place in the ready letter the anchors put an accent; and where
        the anchors of a letter put a mark: x from the middle of the letter, y from its top for a mark above, from its foot for one below."""
        cmap, wanted = self.v.cmap, {}
        alone = lambda c: cmap.get(DOTLESS.get(c, ord(c)))
        plain = {where: next((m for m in some if ord(m) in cmap), None) for where, some in PLAIN.items()}
        letters = {c: cmap[ord(c)] for c in MARKED if ord(c) in cmap}
        for name in letters.values():
            wanted.setdefault(name, set()).update(cmap[ord(m)] for m in plain.values() if m)
        for base, mark, *_ in accents.values():
            if ord(mark) in cmap:
                wanted.setdefault(alone(base), set()).add(cmap[ord(mark)])
        rules = _mark_rules(self.v, wanted)
        ready, own = {}, {}
        for letter, (base, mark, *_) in accents.items():
            base, mark = alone(base), cmap.get(ord(mark))
            box = self.box(mark) if (base, mark) in rules and letter not in APOSTROPHE else None
            if not box:
                continue
            x, y = rules[base, mark]
            accent, shift, _ = self.over(cmap[ord(letter)], base)
            have = _hull(accent)
            if any(abs((have[i + 2] - have[i]) - (box[i + 2] - box[i])) * self.k > 4 for i in (0, 1)):
                continue  # the ready letter has another form of the accent: a flatter one for capitals
            ready[letter] = (box[0] + x - have[0] + shift) * self.k, (box[1] + y - have[1]) * self.k
        for where, mark in plain.items():
            over = self.box(cmap[ord(mark)]) if mark else None
            for c, name in letters.items():
                box = self.box(name) if over and (name, cmap[ord(mark)]) in rules else None
                if box:
                    x, y = rules[name, cmap[ord(mark)]]
                    edge, line = (over[1] + y, box[3]) if where == "above" else (over[3] + y, box[1])
                    middle = (over[0] + over[2]) / 2 + x + self.lean * (edge - box[1]) - (box[0] + box[2]) / 2
                    own[c + mark] = middle * self.k, (edge - line) * self.k
        return ready, own


def _hull(boxes):
    return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)


MASK = 0xFFFFFFFFFFFFFFFF


def _glyf_look(glyf, name, depth=0):
    """(contours, foot, top), without unpacking the points."""
    g = glyf[name]
    n = sum(_glyf_look(glyf, c.glyphName, depth + 1)[0] for c in g.components) if g.isComposite() and depth < 8 else max(g.numberOfContours, 0)
    return n, getattr(g, "yMin", 0), getattr(g, "yMax", 0)


def _glyf_contours(glyf, name):
    g = glyf[name]
    if not g.numberOfContours:
        return []
    coords, ends, flags = g.getCoordinates(glyf)
    if len(ends) > TILES:
        return None
    out, start = [], 0
    for end in ends:
        points = [(round(x), round(y), f & 1) for (x, y), f in zip(coords[start:end + 1], flags[start:end + 1])]
        start = end + 1
        if len(points) > 1:
            xs, ys = [p[0] for p in points], [p[1] for p in points]
            x0, y0 = min(xs), min(ys)
            moved = [(x - x0, y - y0, f) for x, y, f in points]
            out.append((sum(map(hash, zip(moved, moved[1:] + moved[:1]))) & MASK, _quadratic_box(points, (x0, y0, max(xs), max(ys)))))
    return out


def _quadratic_box(points, around):
    """The box of a TrueType contour. `around` is the box of all its points: the same, unless a handle sticks out."""
    from fontTools.misc.bezierTools import calcQuadraticBounds
    on, n = [], len(points)
    for i, (x, y, f) in enumerate(points):
        p, q, g = points[i - 1]
        on.append((x, y)) if f else None if g else on.append(((x + p) / 2, (y + q) / 2))  # between two handles lies a point of the curve
    box = _hull([(x, y, x, y) for x, y in on]) if on else around
    if box == around:
        return around
    half = lambda a, b: (a[0], a[1]) if a[2] else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return _hull([box] + [calcQuadraticBounds(half(points[i - 1], p), p[:2], half(points[(i + 1) % n], p)) for i, p in enumerate(points)
                          if not p[2] and not (box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3])])


def _ops(v, name):
    """The drawing operations of a glyph with its components drawn out."""
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    ops = v.recording(name)
    if ops and not any(op == "addComponent" for op, _ in ops):
        return ops
    pen = DecomposingRecordingPen(v.glyph_set)
    v.glyph_set[name].draw(pen)
    return pen.value


def _pen_contours(v, name):
    from fontTools.misc.bezierTools import calcCubicBounds, calcQuadraticBounds
    from .family import OPS
    ops = _ops(v, name)
    if sum(op == "moveTo" for op, _ in ops) > TILES:
        return None
    out, segs, first, at = [], [], None, None
    whole = lambda p: (round(p[0]), round(p[1]))
    for op, args in ops:
        if op == "moveTo":
            first = at = whole(args[0])
            segs = []
        elif op in OPS and args[-1] is not None:
            pts = [whole(p) for p in args]
            if op != "lineTo" or pts[0] != at:
                segs.append((OPS[op], at, *pts))
            at = pts[-1]
        elif op in ("closePath", "endPath"):
            if first is not None and at != first:
                segs.append((1, at, first))
            if segs:
                boxes = [calcCubicBounds(*pts) if o == 2 else calcQuadraticBounds(*pts) if o == 3 and len(pts) == 3 else
                         (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)) for o, *pts in segs]
                x0, y0 = min(p[0] for _, *pts in segs for p in pts), min(p[1] for _, *pts in segs for p in pts)
                out.append((sum(hash((o, *((x - x0, y - y0) for x, y in pts))) for o, *pts in segs) & MASK, _hull(boxes)))
            segs, first = [], None
    return out


def _mark_rules(v, wanted):
    """{(letter, mark): (x, y) the mark is moved by} from the feature `mark`, for {letter: its marks}: in every lookup the first subtable
    that answers has the word, and the last lookup."""
    from .checks.layout import _feature_lookups, _lookups
    out = {}
    if not wanted or "GPOS" not in v.font:
        return out
    table = v.font["GPOS"].table
    lookups = _lookups(table)
    for i in sorted(_feature_lookups(table, "mark")):
        kind, subs = lookups[i]
        done = set()
        for st in subs if kind == 4 else ():
            marks = dict(zip(st.MarkCoverage.glyphs, st.MarkArray.MarkRecord))
            for letter, record in zip(st.BaseCoverage.glyphs, st.BaseArray.BaseRecord):
                for mark in wanted.get(letter, ()):
                    m = marks.get(mark)
                    a = record.BaseAnchor[m.Class] if m else None
                    if a is not None and m.MarkAnchor is not None and (letter, mark) not in done:
                        done.add((letter, mark))
                        out[letter, mark] = a.XCoordinate - m.MarkAnchor.XCoordinate, a.YCoordinate - m.MarkAnchor.YCoordinate
    return out


def set_mark(v, letter, mark):
    """(x, y): how far the anchors move a mark that follows a letter, both by glyph name."""
    return _mark_rules(v, {letter: {mark}}).get((letter, mark), (0, 0))


# ------------------------------------------------------------------ lines that are almost straight

HAIR, LONG = 3.2, 150     # thousandths of the em: what still counts as missing the straight by a hair, and the shortest line looked at


def leaning(v):
    """({glyph: [(x1, y1, x2, y2)]}, how many glyphs were looked at): long lines that miss the vertical or the horizontal by a hair, in font
    units. In a slanted font only the horizontal ones: a diagonal may come close to the vertical there."""
    from .family import slanted
    out, k = {}, scale(v)
    names = list(dict.fromkeys(n for cp, n in sorted(v.cmap.items()) if cp < ENCODED))[:MANY]
    across_only = slanted(v)
    for name in names:
        found = []
        for x1, y1, x2, y2 in _straight(v, name):
            dx, dy = abs(x2 - x1) * k, abs(y2 - y1) * k
            if dx > LONG and 0 < dy <= HAIR or dy > LONG and 0 < dx <= HAIR and not across_only:
                found.append((x1, y1, x2, y2))
        if found:
            out[name] = found
    return out, len(names)


def _straight(v, name):
    """(x1, y1, x2, y2) of the lines a glyph draws itself; what its components draw is told once, of the letter they come from."""
    if v.facts.get("outline") == "glyf":
        glyf = v.font["glyf"]
        g = glyf[name]
        if g.numberOfContours <= 0:
            return
        coords, ends, flags = g.getCoordinates(glyf)
        start = 0
        for end in ends:
            for i in range(start, end + 1):
                j = i + 1 if i < end else start
                if flags[i] & 1 and flags[j] & 1:
                    yield (*coords[i], *coords[j])
            start = end + 1
        return
    first = at = None
    for op, args in v.recording(name):
        if op == "moveTo":
            first = at = args[0]
        elif op == "lineTo":
            yield (*at, *args[0])
            at = args[0]
        elif op in ("curveTo", "qCurveTo") and args[-1] is not None:
            at = args[-1]
        elif op == "closePath" and first and at != first:
            yield (*at, *first)


# ------------------------------------------------------------------ what one font says about itself

def zones(boxes):
    """{(letter, what the group shares, edge): how far from the line of its group}, for the groups that have a line, and {(group, edge): the line}.
    Cyrillic е with the drawing of e is no second witness."""
    away, line = {}, {}
    for title, chars, edge in ZONES:
        got = {c: boxes[c] for c in chars if c in boxes}
        ends = [b[edge] for c, b in got.items() if got.get(TWIN.get(c)) != b]
        if len(ends) < 4:
            continue
        at = statistics.median(ends)
        if sum(abs(y - at) <= 1.5 for y in ends) >= 0.7 * len(ends):
            line[title, edge] = at
            away.update({(c, title, edge): b[edge] - at for c, b in got.items()})
    return away, line


def fit(accents):
    """{accented letter: (x, y) it is away from where the letter and the accent say it should be}: every letter has a middle of its
    own, every accent a height; what is left over is the slip of one glyph. Only where both are seen four times."""
    out = {}
    for case in (str.islower, str.isupper):
        rows = {c: r for c, r in accents.items() if case(r[0]) and r[0] not in APOSTROPHE}
        by_base, by_mark = {}, {}
        for r in rows.values():
            by_base.setdefault(r[0], []).append(r)
            by_mark.setdefault(r[1], []).append(r)
        left = {}
        for axis in (2, 3):
            of_base, of_mark = dict.fromkeys(by_base, 0), dict.fromkeys(by_mark, 0)
            for _ in range(6):
                for b, rs in by_base.items():
                    of_base[b] = statistics.median(r[axis] - of_mark[r[1]] for r in rs)
                for m, rs in by_mark.items():
                    of_mark[m] = statistics.median(r[axis] - of_base[r[0]] for r in rs)
            for c, r in rows.items():
                if len(by_base[r[0]]) >= 4 and len(by_mark[r[1]]) >= 4:
                    left.setdefault(c, []).append(r[axis] - of_base[r[0]] - of_mark[r[1]])
        out.update({c: tuple(e) for c, e in left.items()})
    return out
