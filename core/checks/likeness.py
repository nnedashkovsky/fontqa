"""One is not like the others (categories C and D): an accent aside, a bracket lower than its partner, a letter off the line.

The numbers come from core/kin.py. Two things may testify against a glyph: its own font (fourteen letters end on one line, the
fifteenth does not) and its family (seven styles have the accent over the middle of e, the eighth has it 60 units aside).
A family of three styles or more has the last word: what several of its styles have is a decision. What no design explains,
a bracket lower than its partner, needs no family.
"""

import statistics
from collections import Counter

from . import Hit, NotAsked, check, sfnt
from .. import family, kin
from ..figures import CANDIDATES, place, row as in_a_row, side
from ..fontview import glyph_label
from .siblings import _names

SURE = 5             # from this difference on (thousandths of the em) nobody meant it; less may be rounding
FEW = 3              # styles from which on a family can testify


def _styles(group):
    """[(rung, its row when the row can testify, else None)], every style once."""
    rows = family.ladders(group)
    out, seen = [], set()
    for row in rows:
        for r in row:
            if r.label in row.judged and r.label not in seen:
                seen.add(r.label)
                out.append((r, row))
    # one or two styles, and variable fonts: the default master speaks for itself
    out += [(r, None) for r in family.rungs(group) if r.label not in seen]
    return out


def _slip(row, label, has):
    """Whether what a style has is a slip: no more than a quarter of the styles of its row have it. `has(rung)` tells."""
    return row is None or len(row) < FEW or sum(bool(has(r)) for r in row) <= max(1, len(row) // 4)


def _apart(row, r, values, limit, agree):
    """{key: (how far x, how far y, (what the others have))} where this style leaves what at least two thirds of its row agree on.
    `values(rung)` gives {key: (x, y)}."""
    mine, out = values(r), {}
    everyone = [values(o) for o in row]
    for key, here in mine.items():
        there = [vs[key] for vs in everyone if key in vs]
        if len(there) < FEW:
            continue
        usual = [statistics.median(x[axis] for x in there) for axis in (0, 1)]
        for axis in (0, 1):
            near = [x for x in there if abs(x[axis] - usual[axis]) <= agree]
            if abs(here[axis] - usual[axis]) > limit and len(near) >= max(2, len(there) * 2 / 3):
                out[key] = here[0] - usual[0], here[1] - usual[1], usual
                break
    return out


def _beside(row, r, most=2):
    """The nearest styles of the row, for comparison."""
    at = next(n for n, o in enumerate(row) if o is r)
    return sorted((o for o in row if o is not r), key=lambda o: abs(row.index(o) - at))[:most]


def _once(name, fn):
    """`fn(rung)`, worked out once for a style: every style of a row asks for the same numbers of all the others."""
    return lambda r: r.views[0]._memo(("likeness", name), lambda: fn(r))


def _glyph(r, c):
    return r.views[0].cmap[ord(c)]


def _aside(x, y):
    """'60 right, 12 up', under a picture."""
    return ", ".join(f"{abs(round(d))} {word}" for d, word in ((x, "right" if x > 0 else "left"), (y, "up" if y > 0 else "down")) if abs(d) >= 5) or "0"


def _off(x, y, than):
    """'60 to the right and 12 above its place in the other styles'."""
    said = [f"{abs(round(d))} {word}" for d, word in ((x, "to the right" if x > 0 else "to the left"), (y, "above" if y > 0 else "below")) if abs(d) >= 5]
    return " and ".join(said) + (" of" if abs(y) < 5 else "") + f" its place {than}"


def _compare(row, r, c, note, others=""):
    """The character in this style and in its neighbours."""
    cells = [{"file": r.views[0].rel, "glyphs": [_glyph(r, c)], "odd": True, "note": note}]
    cells += [{"file": o.views[0].rel, "glyphs": [_glyph(o, c)], "note": others} for o in _beside(row, r) if ord(c) in o.views[0].cmap]
    return side(cells)


# ------------------------------------------------------------------ accents

def _parts(r):
    """[(letter, mark, contours of the accent here, contours it has elsewhere, letters that have them)]: a dieresis with one dot."""
    by_mark = {}
    for c, (_, mark, _, _, n) in kin.of(r.views[0])["accents"].items():
        by_mark.setdefault(mark, []).append((c, n))
    out = []
    for mark, found in by_mark.items():
        usual, times = Counter(n for _, n in found).most_common(1)[0]
        if len(found) >= 4 and usual <= 3 and times >= 0.75 * len(found):
            like = [c for c, n in found if n == usual]
            out += [(c, mark, n, usual, like) for c, n in found if n != usual]
    return out


def _n_parts(n):
    return f"{n} part{'s' if n != 1 else ''}"


def _european(accents):
    """Letters of Latin and Cyrillic with one accent: Greek accents stand beside the capital."""
    return {c: a for c, a in accents.items() if ord(c) < 0x370 or 0x400 <= ord(c) < 0x530 or 0x1E00 <= ord(c) < 0x1F00}


_fit = _once("fit", lambda r: kin.fit(_european(kin.of(r.views[0])["accents"])))


def _own_places(accents):
    """{letter: (x, y)}: accents far from where the letter and the accent say, in a font whose other accents are where they say."""
    if any(a[4] > 3 for a in accents.values()):
        return {}  # accents laid out of pieces
    left = kin.fit(accents)
    if len(left) < 12 or sum(max(map(abs, e)) <= 10 for e in left.values()) < 0.9 * len(left):
        return {}
    return {c: e for c, e in left.items() if abs(e[0]) > 40 or abs(e[1]) > 40 and c not in kin.OWN_BREVE}


@check(id="glyphs.accents", category="C", scope="family", applies=sfnt, prepare=kin.of,
       confirm=lambda vs: f"{sum(len(kin.of(v)['accents']) for v in vs):,} accented letters: every accent is whole and in its place",
       title="Accents are whole and in their place",
       classification="Glyphs / Accented letters / Parts and place of the accent",
       what="the accent of a letter has as many parts as the same accent has over the other letters, and it stands where the other styles of "
            "the family have it",
       basis="An accent is drawn once and set over many letters. One dot of ё, or an acute 60 units aside, comes from a slip in one glyph: "
             "the same accent over the other letters and the same letter in the other styles show how it should be.",
       fix="Put the accent back: in the source, set it as a component on the anchor of the letter.", severity="medium",
       symptoms=("All applications: one accented letter looks broken or crooked among the others",))
def accents(group):
    styles = _styles(group)
    if not any(kin.of(r.views[0])["accents"] for r, _ in styles):
        raise NotAsked
    for r, row in styles:
        v = r.views[0]
        have = kin.of(v)["accents"]
        odd = [p for p in _parts(r) if _slip(row, r.label, lambda o, c=p[0]: any(q[0] == c for q in _parts(o)))]
        if odd:
            names = [_glyph(r, c) for c, *_ in odd]
            like = lambda p: sorted(p[4], key=lambda c: c.islower() != p[0].islower())
            yield Hit(key="an accent with a part too many or too few", files=r.files, severity="high",
                      measured=", ".join(f"{c}: {n}" for c, _, n, _, _ in odd[:6]), expected=", ".join(dict.fromkeys(f"{p[3]} as in {' '.join(like(p)[:4])}" for p in odd[:6])),
                      names=names, glyphs=[f"{glyph_label(v, _glyph(r, p[0]))}: {_n_parts(p[2])}, {p[3]} in {' '.join(like(p)[:6])}" for p in odd],
                      places=[in_a_row([_glyph(r, c) for c in (p[0], *like(p)[:3])], odd=[_glyph(r, p[0])], note=f"{_n_parts(p[2])} here, {p[3]} in the others", lines=[]) for p in odd[:CANDIDATES]],
                      summary=f"{_names([p[0] for p in odd])}: the accent has {'more' if odd[0][2] > odd[0][3] else 'fewer'} parts than over the other letters")
        broken = {p[0] for p in odd}
        if row:
            far = _apart(row, r, _fit, 25, 12)
        else:
            far = {c: (x, y, None) for c, (x, y) in _own_places(_european(have)).items()}
        far = {c: d for c, d in far.items() if c not in broken}
        if far:
            order = sorted(far, key=lambda c: -max(map(abs, far[c][:2])))
            worst = max(map(abs, far[order[0]][:2]))
            than = "in the other styles" if row else "over the other letters"
            yield Hit(key="an accent out of place", files=r.files, measured=f"up to {round(worst)}/1000 em away", expected=f"its place {than}",
                      action=None if worst >= 40 else "confirm", severity=None if worst >= 40 else "low", names=[_glyph(r, c) for c in order],
                      glyphs=[f"{glyph_label(v, _glyph(r, c))}: {_off(*far[c][:2], than)}" for c in order],
                      places=[_compare(row, r, c, _aside(*far[c][:2])) if row else
                              in_a_row([_glyph(r, c), *[_glyph(r, o) for o in have if o not in far and have[o][0] == have[c][0]][:3]], odd=[_glyph(r, c)], note=_aside(*far[c][:2]), lines=[]) for c in order[:CANDIDATES]],
                      summary=f"{r.label}: the accent of {order[0]} stands {_off(*far[order[0]][:2], than)}" if len(order) == 1 else f"{r.label}: the accents of {_names(order)} are out of their place")


# ------------------------------------------------------------------ pairs and signs

@check(id="glyphs.brackets", category="C", scope="outline", applies=sfnt,
       confirm=lambda vs: f"{sum(all(ord(c) in v.cmap for c in p) for v in vs for p in kin.PAIRS)} pairs of brackets and signs stand at one height",
       title="Paired signs match",
       classification="Glyphs / Brackets, quotes, < and > / Height and width of the pair",
       what="( ), [ ], { }, « », ‹ ›, < >, ≤ ≥ stand at one height and are equally wide",
       basis="The second sign of a pair is the mirror image of the first. When one of them is moved or redrawn, the other has to follow.",
       fix="Mirror the good one again, or set both to one height.", severity="medium",
       symptoms=("All applications: a bracket that closes lower than it opens, quotes that jump",))
def brackets(v):
    boxes = kin.of(v)["boxes"]
    if not any(a in boxes and b in boxes for a, b in kin.PAIRS):
        raise NotAsked
    odd, uneven = [], 8 if family.slanted(v) else 3.5  # the slant itself makes the second of the pair a little wider or narrower
    for a, b in kin.PAIRS:
        if a in boxes and b in boxes:
            p, q = boxes[a], boxes[b]
            foot, top, wide = q[1] - p[1], q[3] - p[3], (q[2] - q[0]) - (p[2] - p[0])
            wide = wide if abs(wide) > uneven else 0
            if max(abs(foot), abs(top)) > 1.5 or wide:
                odd.append((a, b, foot, top, wide))
    if odd:
        odd.sort(key=lambda o: -max(map(abs, o[2:4])))
        high = [o for o in odd if max(map(abs, o[2:4])) > 1.5]
        said = lambda o: ", ".join(x for x in ([f"{o[1]} is {_moved(*o[2:4])}"] if max(map(abs, o[2:4])) > 1.5 else []) + ([f"{o[1]} is {abs(round(o[4]))} {'wider' if o[4] > 0 else 'narrower'}"] if o[4] else []))
        sure = max(map(abs, odd[0][2:4])) >= SURE
        names = lambda o: (v.cmap[ord(o[0])], v.cmap[ord(o[1])])
        yield Hit(key="signs of a pair differ", measured="; ".join(said(o) for o in odd[:4]), expected="one height, one width", action=None if sure else "confirm", severity=None if sure else "low",
                  names=[names(o) for o in odd], glyphs=[f"{o[0]}{o[1]}: {said(o)}" for o in odd], places=[in_a_row(names(o), odd=names(o)[1:], note=said(o), lines=[round(boxes[o[0]][edge] / kin.scale(v)) for edge in (1, 3)]) for o in odd],
                  summary=f"{_names([o[0] + o[1] for o in (high or odd)])} {'do not stand at one height' if high else 'are not equally wide'}")


def _moved(foot, top):
    """'6 lower', '3 taller at the top': how the second sign stands to the first."""
    if abs(foot - top) <= 1.5:
        return f"{abs(round(foot))} {'higher' if foot > 0 else 'lower'}"
    return " and ".join(f"{abs(round(d))} {'higher' if d > 0 else 'lower'} at the {end}" for d, end in ((foot, "foot"), (top, "top")) if abs(d) > 1.5)


def _odd_signs(r):
    """({sign: its width}, the width of the others, how many share it) of the signs that leave the width of the most."""
    widths = kin.of(r.views[0])["signs"]
    if len(widths) < 5:
        return {}, 0, 0
    usual, times = Counter(round(w) for w in widths.values()).most_common(1)[0]
    if times < 0.7 * len(widths):
        return {}, 0, 0
    return {c: w for c, w in widths.items() if abs(w - usual) > 1}, usual, times


@check(id="glyphs.sign_widths", category="C", scope="family", applies=sfnt, prepare=kin.of,
       confirm=lambda vs: f"signs of arithmetic measured in {len({v.label() for v in vs})} styles",
       title="Signs of arithmetic share one width",
       classification="Glyphs / Widths / + − = × ÷ < >",
       what="when most of + − = × ÷ < > ± ≠ ≤ ≥ ≈ ¬ have one width, the others have it too",
       basis="Signs of one width let formulas and columns line up; designers draw them on the width of the figures or of the plus. One sign that "
             "leaves the width was edited alone.",
       fix="Give the sign the width of the others, with the drawing in the middle.", severity="low", action="confirm",
       symptoms=("All applications: columns with this sign do not line up",))
def sign_widths(group):
    styles = _styles(group)
    if all(len(kin.of(r.views[0])["signs"]) < 5 for r, _ in styles):
        raise NotAsked
    for r, row in styles:
        odd, usual, times = _odd_signs(r)
        odd = {c: w for c, w in odd.items() if _slip(row, r.label, lambda o, c=c: c in _odd_signs(o)[0])}
        if odd:
            v = r.views[0]
            names, like = [_glyph(r, c) for c in odd], [_glyph(r, c) for c, w in kin.of(v)["signs"].items() if abs(w - usual) <= 1]
            far = {c: w - usual for c, w in odd.items()}
            yield Hit(key="a sign with a width of its own", files=r.files, measured=", ".join(f"{c} {round(w)}" for c, w in odd.items()), expected=f"{usual}, the width of {times} others",
                      action="fix" if row else None, names=names, glyphs=[f"{glyph_label(v, _glyph(r, c))}: {round(odd[c])}, {abs(round(d))} {'wider' if d > 0 else 'narrower'} than the others" for c, d in far.items()],
                      places=[in_a_row([like[0], _glyph(r, c), like[-1]], odd=[_glyph(r, c)], note=f"{far[c]:+.0f}") for c in odd],
                      summary=f"{r.label}: {_names(list(odd))} {'has' if len(odd) == 1 else 'have'} another width than the other {times} signs of arithmetic")


# ------------------------------------------------------------------ another sign

AWAY = 45            # thousandths of the em by which its foot or its top leaves those of all other styles
PATTERN = 12         # contours from which on a sign is a pattern, and may have more dots in one style


def _misplaced(row, r):
    """{character: (contours here, contours there, how far the foot is away, how far the top)} where this style alone has another drawing.
    Styles that draw most signs in ways of their own, as ornaments do, say nothing about each other."""
    mine, others = kin.of(r.views[0])["looks"], [kin.of(o.views[0])["looks"] for o in row if o is not r]
    out, agreed, asked = {}, 0, 0
    for c, (n, *ends) in mine.items():
        there = [o[c] for o in others if c in o]
        if len(there) < 2:
            continue
        asked, one = asked + 1, len({x[0] for x in there}) == 1
        agreed += one
        if one and there[0][0] != n and there[0][0] <= PATTERN:
            off = []
            for end, others_end in zip(ends, list(zip(*there))[1:]):
                low, high = min(others_end), max(others_end)
                d = end - high if end > high else end - low if end < low else 0
                off.append(d if abs(d) > max(AWAY, 2 * (high - low)) else 0)
            if any(off):
                out[c] = n, there[0][0], *off
    return out if agreed >= 0.75 * asked else {}


def _whose(r, c):
    """The character whose drawing stands in the place of c: another glyph of this font, contour for contour."""
    v, looks = r.views[0], kin.of(r.views[0])["looks"]
    name, mine = v.cmap[ord(c)], None
    for o, look in looks.items():
        if o != c and look == looks[c]:
            mine = mine or kin.digests(v, name)
            if v.cmap[ord(o)] == name or mine and kin.digests(v, v.cmap[ord(o)]) == mine:
                return o


@check(id="glyphs.same_sign", category="C", scope="family", applies=lambda v: sfnt(v) and not v.variable, prepare=kin.of,
       confirm=lambda vs: f"{max(len(kin.of(v)['looks']) for v in vs):,} characters compared across {len({v.label() for v in vs})} styles: nowhere another sign",
       title="A character is the same sign in every style",
       classification="Glyphs / Drawings / Another sign in one style",
       what="no style has quite another drawing at a character than all the others: another number of contours, and its foot or its top elsewhere",
       basis="A glyph pasted into the wrong slot of one master stays there for years: nobody types ∏ or ° in the Light Italic while drawing it. "
             "In a text set in that style 20° becomes 20ï.",
       fix="Put the sign of the other styles in its place.", severity="high",
       symptoms=("All applications: in one style another sign is printed than the one typed",))
def same_sign(group):
    styles = _styles(group)
    if not any(row for _, row in styles):
        raise NotAsked
    for r, row in styles:
        found = {c: (x, _whose(r, c)) for c, x in _misplaced(row, r).items()} if row else {}
        found = {c: (x, whose) for c, (x, whose) in found.items() if whose or len(row) > FEW}  # two others may agree by chance
        if not found:
            continue

        def said(c):
            (n, usual, foot, top), whose = found[c]
            ends = [f"{word} {abs(round(d))} {'higher' if d > 0 else 'lower'}" for word, d in (("foot", foot), ("top", top)) if d]
            return f"the drawing of {whose}" if whose else ", ".join([f"{n} contour{'s' if n != 1 else ''}, {usual} in the other styles", *ends])
        order = sorted(found, key=lambda c: (not found[c][1], -max(map(abs, found[c][0][2:]))))
        v, sure = r.views[0], any(whose or max(map(abs, x[2:])) >= 150 for x, whose in found.values())
        yield Hit(key="another sign in one style", files=r.files, measured="; ".join(f"{c}: {said(c)}" for c in order[:3]), expected="the sign the other styles have",
                  action=None if sure else "confirm", severity=None if sure else "medium", names=[_glyph(r, c) for c in order],
                  glyphs=[f"{glyph_label(v, _glyph(r, c))}: {said(c)}" for c in order], places=[_compare(row, r, c, said(c)) for c in order[:CANDIDATES]],
                  summary=f"{r.label}: {_names(order)} {'is another sign' if len(order) == 1 else 'are other signs'} than in the other styles")


# ------------------------------------------------------------------ alignment

_lines = _once("zones", lambda r: kin.zones(kin.of(r.views[0])["boxes"]))


@check(id="outline.zones", category="C", scope="family", applies=sfnt, prepare=kin.of,
       confirm=lambda vs: f"heights of {len({v.label() for v in vs})} styles: letters of one kind end on one line",
       title="Letters of one kind end on one line",
       classification="Outlines / Alignment / Overshoot, baseline, x-height, cap height",
       what="round letters go past the baseline and the x-height by the same amount, flat ones end on the line, ascenders and figures on theirs",
       basis="The eye sees a letter that stops short of the line as smaller, and hinting snaps to the line only what is within a unit or two of it. "
             "The other letters of the kind say where the line is, the other styles whether a letter leaves it on purpose.",
       fix="Move the extreme points of the listed letters to the line of the others.", severity="low",
       symptoms=("All applications: one letter looks smaller or dances in the line, at small sizes by a whole pixel",))
def zones(group):
    styles = _styles(group)
    if not any(_lines(r)[1] for r, _ in styles):
        raise NotAsked
    for r, row in styles:
        away, line = _lines(r)
        if row:
            far = {k: x for k, (x, _, _) in _apart(row, r, lambda o: {k: (d, 0) for k, d in _lines(o)[0].items()}, 2.5, 1.5).items()}
            if family.slanted(r.views[0]):  # a cursive г, п or т has a round head
                far = {k: x for k, x in far.items() if k[0] not in "вгпт" or k[2] != 3}
        else:
            far = {k: d for k, d in away.items() if abs(d) > 4.5}
            crowd = Counter((title, edge) for c, title, edge in far if (kin.TWIN.get(c), title, edge) not in far)  # three letters and more are a habit
            far = {k: d for k, d in far.items() if crowd[k[1], k[2]] <= 2}
        far = {k: d for k, d in far.items() if 2.5 < abs(away[k]) <= 40}  # more is another form: figures of old style, a letter with a tail
        if not far:
            continue
        v, by = r.views[0], {}
        for (c, title, edge), _ in far.items():
            by.setdefault(c, []).append((title, edge, away[c, title, edge]))
        order = sorted(by, key=lambda c: -max(abs(d) for *_, d in by[c]))
        worst = max(abs(d) for *_, d in by[order[0]])
        said = lambda c: ", ".join(f"{abs(round(d))} {'above' if d > 0 else 'below'} the {'top' if edge == 3 else 'foot'} of the {title}" for title, edge, d in by[c])
        k, places = 1 / kin.scale(v), []
        for c in order[:CANDIDATES]:
            box = kin.of(v)["boxes"][c]
            marks = [m for title, edge, d in by[c] for m in ({"y": round(line[title, edge] * k), "name": f"the other {title}"},
                     {"at": [round((box[0] + box[2]) / 2 * k), round(box[edge] * k)], "r": round(max(30, 2 * abs(d)) * k), "edge": ["y", round(line[title, edge] * k)], "note": f"{d:+.0f}"})]
            places.append(place(_glyph(r, c), *marks, note=said(c)))
        sure = bool(row) and worst >= SURE
        yield Hit(key="a letter off the line of its kind", files=r.files, measured="; ".join(f"{c}: {said(c)}" for c in order[:3]), expected="the line the others end on",
                  action=None if sure else "confirm", names=[_glyph(r, c) for c in order], glyphs=[f"{glyph_label(v, _glyph(r, c))}: {said(c)}" for c in order], places=places,
                  summary=f"{r.label}: {_names(order)} {'ends' if len(order) == 1 else 'end'} off the line of the letters of {'its' if len(order) == 1 else 'their'} kind" + (", the other styles do not" if row else ""))


@check(id="outline.near_straight", category="C", scope="outline", applies=sfnt,
       confirm=lambda vs: "no long line misses the vertical or the horizontal by a hair",
       title="Straight lines are straight",
       classification="Outlines / Lines / Almost vertical, almost horizontal",
       what="no line longer than 150 thousandths of the em leans by 3 units or less",
       basis="A stem that leans by two units is not a design, it is a point that slipped. On screen it makes a step in the edge; the hinter "
             "does not take it for a stem.",
       fix="Align the two end points of the line (Glyphs: select them, set one x or y).", severity="low", action="confirm",
       symptoms=("Large sizes on screen: a step in the edge of a stem",))
def near_straight(v):
    found, looked = kin.leaning(v)
    if not looked:
        raise NotAsked
    if not found or len(found) > max(8, 0.1 * looked):  # a tenth of the font leans: drawn like that
        return
    k = kin.scale(v)
    off = lambda s: min(abs(s[2] - s[0]), abs(s[3] - s[1])) * k
    order = sorted(found, key=lambda n: -max(map(off, found[n])))
    marks = lambda n: [{"at": [round(x1 if abs(y2 - y1) > abs(x2 - x1) else x2), round(y1 if abs(y2 - y1) > abs(x2 - x1) else y2)], "r": round(12 / k),
                        "edge": ["x", x2] if abs(y2 - y1) > abs(x2 - x1) else ["y", y1], "note": f"off by {off((x1, y1, x2, y2)):.3g}"} for x1, y1, x2, y2 in found[n]]
    say = lambda n: "; ".join(f"{max(abs(x2 - x1), abs(y2 - y1)):g} units long, {min(abs(x2 - x1), abs(y2 - y1)):g} off the {'vertical' if abs(y2 - y1) > abs(x2 - x1) else 'horizontal'}" for x1, y1, x2, y2 in found[n][:3])
    n = len(order)
    yield Hit(key="lines a hair off the straight", measured=f"{n} glyph{'s' if n != 1 else ''}, off by up to {max(off(s) for s in found[order[0]]):.3g}/1000 em", expected="0", names=order,
              glyphs=[f"{glyph_label(v, g)}: {say(g)}" for g in order], places=[place(g, *marks(g)) for g in order[:CANDIDATES]],
              summary=f"{n} glyph{'s' if n != 1 else ''} with a line that is almost vertical or horizontal: {_names([_shown(v, g) for g in order])}")


def _shown(v, name):
    cp = v.char_of(name)
    return chr(cp) if cp and chr(cp).isprintable() else name


# ------------------------------------------------------------------ letters of two scripts

def _unlike(r):
    """{letter: (twin, whether the outline is the same, differences)} where most twins are one drawing and these are not."""
    twins = kin.of(r.views[0])["twins"]
    if len(twins) < 8 or sum(d is None for _, _, d in twins.values()) < 0.7 * len(twins):
        return {}
    out = {}
    for c, (twin, same, d) in twins.items():
        if d and max(map(abs, d)) > 1.5 and (same or c not in "Кк" and max(map(abs, d[:4])) <= 25 and abs(d[4]) <= 40):
            out[c] = twin, same, d
    return out


_strangers = _once("twins", _unlike)


@check(id="glyphs.script_twins", category="C", scope="family", applies=sfnt, prepare=kin.of,
       confirm=lambda vs: f"{sum(len(kin.of(v)['twins']) for v in vs)} pairs like А and A compared",
       title="Letters two scripts share are the same",
       classification="Glyphs / Latin, Cyrillic, Greek / А and A, о and o, і and i",
       what="where Cyrillic and Greek letters have the drawing of their Latin twins, all of them have it, with the same side bearings and width",
       basis="А and A are one shape and are drawn once. When most pairs agree to the point and one does not, the Latin letter was edited and "
             "its twin was left behind.",
       fix="Make the letter a component of its twin again, or copy outline, side bearings and width.", severity="medium",
       symptoms=("All applications: the same letter is spaced or drawn differently in a Russian and in an English word",))
def script_twins(group):
    styles = _styles(group)
    if all(len(kin.of(r.views[0])["twins"]) < 8 for r, _ in styles):
        raise NotAsked
    for r, row in styles:
        v = r.views[0]
        # the same outline with another width is never meant; a slightly different outline in every style is
        odd = {c: o for c, o in _strangers(r).items() if o[1] or _slip(row, r.label, lambda x, c=c: c in _strangers(x))}
        for same, key in ((True, "a letter with the outline of its twin and other spacing"), (False, "a letter drawn a little differently from its twin")):
            some = {c: o for c, o in odd.items() if o[1] == same}
            if not some:
                continue
            order = sorted(some, key=lambda c: -max(map(abs, some[c][2])))
            worst = max(map(abs, some[order[0]][2]))
            say = lambda c: _twin_said(*some[c])
            yield Hit(key=key, files=r.files, measured=", ".join(f"{c}: {say(c)}" for c in order[:4]), expected="as the Latin twin", action=None if worst >= 10 else "confirm", severity=None if worst >= 10 else "low",
                      names=[(_glyph(r, c), _glyph(r, some[c][0])) for c in order], glyphs=[f"{c} (U+{ord(c):04X}) and {some[c][0]} (U+{ord(some[c][0]):04X}): {say(c)}" for c in order],
                      places=[in_a_row([_glyph(r, c), _glyph(r, some[c][0])], odd=[_glyph(r, c)], note=say(c)) if same else place(_glyph(r, c), note=say(c), twin=_glyph(r, some[c][0])) for c in order[:CANDIDATES]],
                      summary=f"{_names(order)} {'has the outline of its Latin twin' if len(order) == 1 else 'have the outlines of their Latin twins'} and other spacing" if same else
                              f"{_names(order)} {'is' if len(order) == 1 else 'are'} drawn a little differently from {'its Latin twin' if len(order) == 1 else 'their Latin twins'}, the other pairs are one drawing")


def _twin_said(twin, same, d):
    left, foot, right, top, wide = d
    said = []
    if abs(wide) > 1:
        said.append(f"{abs(round(wide))} {'wider' if wide > 0 else 'narrower'} than {twin}")
    if same and abs(left) > 1:
        said.append(f"left side bearing {left:+.0f}")
    elif not same:
        said += [f"{'top' if name == 'top' else name} {x:+.0f}" for name, x in (("left edge", left), ("foot", foot), ("right edge", right), ("top", top)) if abs(x) > 1]
    return ", ".join(said) or f"not the outline of {twin}"


# ------------------------------------------------------------------ anchors

def _level(r):
    """{letter + mark: (x, y)}: the place of a mark over a letter against its usual place over the letters of its kind in this style. Anchors
    that all move up with the weight are a design."""
    places, out = kin.of(r.views[0])["anchors"], {}
    kinds = {}
    for k in places:
        kinds.setdefault((k[1], k[0].isupper()), []).append(k)
    for some in kinds.values():
        x, y = (statistics.median(places[k][axis] for k in some) for axis in (0, 1))
        out.update({k: (places[k][0] - x, places[k][1] - y) for k in some})
    return out


_own_anchors = _once("anchors", _level)


@check(id="layout.anchors", category="D", scope="family", applies=sfnt, prepare=kin.of,
       confirm=lambda vs: f"{sum(len(kin.of(v)['anchors']) for v in vs):,} anchors of letters: accents land where they should",
       title="Anchors put accents in their place",
       classification="OpenType layout / GPOS mark / Place of the anchor",
       what="an accent typed after its letter lands where the ready letter has it, and where the other styles put it",
       basis="A ready é is a drawing, e followed by a combining acute is set by the anchors. When the two disagree, one text shows two places for "
             "one accent; when one style puts it elsewhere than the others, its anchor was moved or left behind.",
       fix="Move the anchor of the letter, so that the accent lands where the ready letter and the other styles have it.", severity="medium",
       symptoms=("All applications: accents typed as separate characters fly off or sit aside, over one letter",))
def anchors(group):
    styles = _styles(group)
    if not any(kin.of(r.views[0])["anchors"] or kin.of(r.views[0])["ready"] for r, _ in styles):
        raise NotAsked
    for r, row in styles:
        v, mine = r.views[0], kin.of(r.views[0])
        ready = _european(mine["ready"])
        near = sum(max(map(abs, d)) <= 10 for d in ready.values())
        own = {c: d for c, d in ready.items() if max(map(abs, d)) > 15} if len(ready) >= 8 and near >= 0.8 * len(ready) else {}
        own = {c: d for c, d in own.items() if _slip(row, r.label, lambda o, c=c: max(map(abs, kin.of(o.views[0])["ready"].get(c, (0,)))) > 15)}
        far = {k: d[:2] for k, d in _apart(row, r, _own_anchors, 25, 10).items()} if row else {}
        letters = {mine["accents"][c][0] for c in own}
        far = {k: d for k, d in far.items() if k[0] not in letters}
        if not own and not far:
            continue
        # the letter tells more than its accents: é è ê ë all go wrong with one anchor of e
        by = {}
        for c, d in own.items():
            by.setdefault(mine["accents"][c][0], []).append((c, d, "in the ready letter"))
        for k, d in far.items():
            by.setdefault(k[0], []).append((k, d, "in the other styles"))
        order = sorted(by, key=lambda b: -max(max(map(abs, d)) for _, d, _ in by[b]))
        top = lambda b: max(by[b], key=lambda i: max(map(abs, i[1])))
        worst = max(map(abs, top(order[0])[1]))
        lands = lambda b: _off(*top(b)[1], top(b)[2])
        glyph = lambda b: v.cmap[ord(b)] if ord(b) in v.cmap else _glyph(r, by[b][0][0][0])
        places = []
        for b in order[:CANDIDATES]:
            c, d, than = top(b)
            mark = mine["accents"][c][1] if than == "in the ready letter" else c[1]
            letter = v.cmap.get(kin.DOTLESS.get(b, ord(b)), glyph(b))
            cells = [{"file": v.rel, "glyphs": [letter, v.cmap[ord(mark)]], "set": True, "odd": True, "note": _aside(*d)}]
            if than == "in the ready letter":
                cells.append({"file": v.rel, "glyphs": [_glyph(r, c)], "note": "the ready letter"})
            else:
                cells += [{"file": o.views[0].rel, "glyphs": [_glyph(o, b), _glyph(o, mark)], "set": True} for o in _beside(row, r) if ord(b) in o.views[0].cmap and ord(mark) in o.views[0].cmap]
            places.append(side(cells))
        yield Hit(key="an anchor out of place", files=r.files, measured=f"up to {round(worst)}/1000 em away", expected="the place of the accent in the ready letter and in the other styles",
                  action=None if worst >= 40 else "confirm", severity=None if worst >= 40 else "low", names=[glyph(b) for b in order],
                  glyphs=[f"{glyph_label(v, glyph(b))}: the accent lands {lands(b)}" + (f" ({''.join(c for c, _, t in by[b] if t == 'in the ready letter')})" if top(b)[2] == "in the ready letter" else "") for b in order],
                  places=places, summary=f"{r.label}: the anchor of {order[0]} puts the accent {lands(order[0])}" if len(order) == 1 else f"{r.label}: the anchors of {_names(order)} put the accent out of its place")
