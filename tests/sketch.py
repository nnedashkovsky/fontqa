"""A family drawn by numbers: letters that look like letters, for tests where boxes are not enough.

Some forty shapes are real (H o s e m A V @ И б …), accents are set over them as components, and every other character is
a comb whose teeth spell its code, so that no two look alike, but for the letters two scripts share (К and K). Everything follows from the thickness of the stem: any weight can
be drawn, and two of them interpolate. The family is sound: the checks find nothing to ask about in it (test_faults.py).
"""

import os
import unicodedata

import fontkit as fk
from core.kin import TWIN
from fontkit import CAP, XH, gname

STEMS = {"Light": 50, "Regular": 80, "Medium": 104, "SemiBold": 126, "Bold": 150, "Black": 190}
OVER = 12           # how far round letters go past the flat ones
K = 0.4142          # two quadratic curves make a quarter of an ellipse
CYRILLIC = [ord(c) for c in "ЁІЇЄЎҐёіїєўґ"] + list(range(0x410, 0x450))
CENTRAL = [ord(c) for c in "İŁłʼĂăĄąĆćČčĎďĐđĘęĚěĞğĢģĪīĮįĶķĹĺĻļĽľŃńŅņŇňŌōŐőŔŕŘřŚśŞşŠšȘșŤťȚțŪūŮůŰűŲųŹźŻżŽžı"]
SIGNS = [0x2116, 0x20BD, 0x2212, 0x2260, 0x2264, 0x2265, 0x2248, 0x221E, 0x2030, 0x2044, 0x2032, 0x2033]
MARKS = [0x300, 0x301, 0x302, 0x303, 0x304, 0x306, 0x307, 0x308, 0x30A, 0x30B, 0x30C, 0x326, 0x327, 0x328]
BELOW = {0x326, 0x327, 0x328}
MATHS = "+−=×÷<>±≠≤≥≈¬"
DOTLESS = {"i": 0x131, "j": 0x131, "і": 0x131}  # what an accent stands on instead of the dotted letter


def chars():
    return sorted({*fk.western(), *CYRILLIC, *CENTRAL, *SIGNS, *MARKS})


# ------------------------------------------------------------------ contours: [(x, y, on the curve)], clockwise is black

def shape(*points):
    """A contour from its corners; a point with a third member is the corner that a quarter of an ellipse turns around."""
    out = []
    for i, p in enumerate(points):
        if len(p) == 2:
            out.append((round(p[0]), round(p[1]), 1))
        else:
            for q in (points[i - 1], points[(i + 1) % len(points)]):
                out.append((round(p[0] * K + q[0] * (1 - K)), round(p[1] * K + q[1] * (1 - K)), 0))
    return out


def bar(x0, y0, x1, y1):
    return shape((x0, y0), (x0, y1), (x1, y1), (x1, y0))


def oval(x0, y0, x1, y1):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return shape((cx, y0), (x0, y0, 0), (x0, cy), (x0, y1, 0), (cx, y1), (x1, y1, 0), (x1, cy), (x1, y0, 0))


def white(contour):
    return contour[::-1]


def ring(x0, y0, x1, y1, w, t):
    return [oval(x0, y0, x1, y1), white(oval(x0 + w, y0 + t, x1 - w, y1 - t))]


def flip(contours, x=None, y=None):
    """Mirrored over a vertical (x) or a horizontal (y) line; black stays black."""
    turn = lambda p: (2 * x - p[0] if x is not None else p[0], 2 * y - p[1] if y is not None else p[1], p[2])
    return [[turn(p) for p in c][::-1] for c in contours]


def comb(code, w, top, wide=380):
    """A box whose upper teeth spell the low byte of the code, the lower ones the high byte."""
    x0, x1 = 60, 60 + wide + 2 * (w - 80)
    step, tooth = (x1 - x0) / 8, 60
    line = lambda bits, base, sign: [p for k in range(8) for p in ((x0 + k * step, base - sign * tooth * (bits >> k & 1)), (x0 + (k + 1) * step, base - sign * tooth * (bits >> k & 1)))]
    points = line(code & 255, top, 1) + line(code >> 8, 0, -1)[::-1]
    kept = [p for i, p in enumerate(points) if p != points[i - 1]]
    corner = lambda a, b, c: (b[0] - a[0]) * (c[1] - b[1]) != (b[1] - a[1]) * (c[0] - b[0])
    return x1 + 60, [shape(*(p for i, p in enumerate(kept) if corner(kept[i - 1], p, kept[(i + 1) % len(kept)])))]


def letters(w):
    """{character: (advance, contours)} of the shapes that are drawn, for a stem of w units."""
    t, g, lo, hi = round(0.8 * w), w - 80, -OVER, XH + OVER
    x0 = 70
    big, small = 490 + 2 * g, 440 + 2 * g                       # right edge of the stems of H and of n
    mid, half = CAP / 2, t / 2
    out = {}

    def put(names, right, *contours, side=70):
        for c in names:
            out[c] = (round(right + side), list(contours))
    put("HН", big, shape((x0, 0), (x0, CAP), (x0 + w, CAP), (x0 + w, mid + half), (big - w, mid + half), (big - w, CAP), (big, CAP), (big, 0),
                         (big - w, 0), (big - w, mid - half), (x0 + w, mid - half), (x0 + w, 0)))
    put("И", big, shape((x0, 0), (x0, CAP), (x0 + w, CAP), (x0 + w, 1.4 * w), (big - w, CAP), (big, CAP), (big, 0), (big - w, 0), (big - w, CAP - 1.4 * w), (x0 + w, 0)))
    put("EЕ", 430 + g, shape((x0, 0), (x0, CAP), (430 + g, CAP), (430 + g, CAP - t), (x0 + w, CAP - t), (x0 + w, mid + half), (400 + g, mid + half),
                             (400 + g, mid - half), (x0 + w, mid - half), (x0 + w, t), (430 + g, t), (430 + g, 0)), side=50)
    put("TТ", 470 + 2 * g, shape((235 + g + 15 - w / 2, 0), (235 + g + 15 - w / 2, CAP - t), (30, CAP - t), (30, CAP), (470 + 2 * g, CAP), (470 + 2 * g, CAP - t),
                                 (250 + g + w / 2, CAP - t), (250 + g + w / 2, 0)), side=30)
    middle, right, apex = 280 + g, 540 + 2 * g, 1.7 * w
    vee = shape((20, CAP), (20 + 1.1 * w, CAP), (middle, apex), (right - 1.1 * w, CAP), (right, CAP), (middle + 0.6 * w, 0), (middle - 0.6 * w, 0))
    put("V", right, vee, side=20)
    inner = lambda y: 20 + 1.1 * w + (middle - 20 - 1.1 * w) * y / (CAP - apex)   # the inner edge of the left leg of A
    cross = 130
    put("AА", right, shape((20, 0), (middle - 0.6 * w, CAP), (middle + 0.6 * w, CAP), (right, 0), (right - 1.1 * w, 0), (2 * middle - inner(cross), cross), (inner(cross), cross), (20 + 1.1 * w, 0)),
        white(shape((inner(cross + t), cross + t), (middle, CAP - apex), (2 * middle - inner(cross + t), cross + t))), side=20)
    put("OО", big + 60, *ring(40, lo, big + 60, CAP + OVER, w, t), side=40)
    put("oо", small + 20, *ring(40, lo, small + 20, hi, w, t), side=40)
    cx, cy, end = (40 + small) / 2, XH / 2, small
    def bow(right, high):
        """c and C"""
        a, b = (40 + right) / 2, high / 2
        return shape((a, lo), (40, lo, 0), (40, b), (40, high + OVER, 0), (a, high + OVER), (right, high + OVER), (right, high + OVER - t), (a, high + OVER - t), (40 + w, high + OVER - t, 0), (40 + w, b),
                     (40 + w, lo + t, 0), (a, lo + t), (right, lo + t), (right, lo))
    put("cс", end, bow(end, XH), side=30)
    put("CС", big + 20, bow(big + 20, CAP), side=30)
    tongue = lambda right, high, x0, x1: bar(x0, high / 2 - half, x1, high / 2 + half)
    put("G", big + 20, bow(big + 20, CAP), tongue(big + 20, CAP, big / 2 + 60, big + 20), side=40)
    for sign, right, high in ("э", end, XH), ("Э", big + 20, CAP):
        put(sign, right, *flip([bow(right, high)], x=(right + 40) / 2), tongue(right, high, 40 + w, right - w - 40), side=40)
    foot = lo + 0.8 * t
    put("eе", end, shape((cx, lo), (40, lo, 0), (40, cy), (40, hi, 0), (cx, hi), (end, hi, 0), (end, cy), (end, cy - half), (40 + w, cy - half), (40 + w, foot, 0), (cx, foot), (end - 10, foot), (end - 10, lo)),
        white(shape((40 + w, cy), (40 + w, hi - t, 0), (cx, hi - t), (end - w, hi - t, 0), (end - w, cy))), side=35)
    put("sѕ", 400 + 2 * g, _snake(40, 400 + 2 * g, w, t, lo, hi), side=40)
    put("SЅ", 460 + 2 * g, _snake(40, 460 + 2 * g, w, t, lo, CAP + OVER), side=40)
    put("Q", big + 60, *ring(40, lo, big + 60, CAP + OVER, w, t), tongue(big, CAP, 40 + w + 40, big + 20 - w), side=40)
    put("З", big, *flip([bow(big, CAP)], x=(big + 40) / 2), *[bar(80, y, big - w - 40, y + 0.6 * t) for y in (0.3 * CAP, 0.55 * CAP)], side=40)
    for sign, right, high in ("u", small, XH), ("U", big, CAP):
        put(sign, right, shape((x0, high), (x0 + w, high), (x0 + w, w + 60), (x0 + w, lo + t, 0), (x0 + w + 40, lo + t), (right - w, lo + t), (right - w, high), (right, high), (right, lo),
                               (x0 + w + 40, lo), (x0, lo, 0), (x0, w + 60)))
    put("ю", x0 + w + 40 + small, bar(x0, 0, x0 + w, XH), *ring(x0 + w + 60, lo, x0 + w + 40 + small, hi, w, t), side=40)
    put("б", small + 20, *ring(40, lo, small + 20, hi, w, t), bar(100, 640, small - 20, 640 + t), side=40)
    stem = small
    bowl = shape((cx, lo), (40, lo, 0), (40, cy), (40, hi, 0), (cx, hi), (stem - w, XH - 8), (stem - w, 740), (stem, 740), (stem, 0), (stem - w, 0), (stem - w, 8))
    hole = white(shape((stem - w, 8 + t), (cx, lo + t), (40 + w, lo + t, 0), (40 + w, cy), (40 + w, hi - t, 0), (cx, hi - t), (stem - w, XH - 8 - t)))
    put("d", stem, bowl, hole)
    put("b", stem + 30, *flip([bowl, hole], x=(stem + 40) / 2 + 15), side=40)
    put("aа", stem, shape((cx, lo), (40, lo, 0), (40, cy), (40, hi, 0), (cx, hi), (stem - w, XH - 8), (stem - w, XH), (stem, XH), (stem, 0), (stem - w, 0), (stem - w, 8)), hole)
    put("pр", stem, *_turn([bowl, hole], stem + 40, XH), side=40)
    put("g", stem, *flip(_turn([bowl, hole], stem + 40, XH), x=(stem + 40) / 2))
    put("n", small, shape((x0, 0), (x0, XH), (small - w - 40, XH), (small, XH, 0), (small, XH - w - 60), (small, 0), (small - w, 0), (small - w, XH - w - 60), (small - w, XH - t, 0), (small - w - 40, XH - t),
                          (x0 + w, XH - t), (x0 + w, 0)))
    far = 700 + 3 * g
    axis = (x0 + far) / 2
    put("m", far, shape((x0, 0), (x0, XH), (far, XH), (far, 0), (far - w, 0), (far - w, XH - t), (axis + w / 2, XH - t), (axis + w / 2, 0), (axis - w / 2, 0), (axis - w / 2, XH - t), (x0 + w, XH - t), (x0 + w, 0)))
    put("k", small, shape((x0, 0), (x0, 740), (x0 + w, 740), (x0 + w, 290), (small - 1.2 * w, XH), (small, XH), (x0 + w + 110 + g / 2, 270), (small, 0), (small - 1.2 * w, 0), (x0 + w, 200), (x0 + w, 0)), side=20)
    put("iі", x0 + w, bar(x0, 0, x0 + w, XH), bar(x0, 600, x0 + w, 600 + w))
    put("j", x0 + w, shape((20, -200), (20, -200 + t), (x0, -200 + t), (x0, XH), (x0 + w, XH), (x0 + w, -200)), bar(x0, 600, x0 + w, 600 + w))
    put("ı", x0 + w, bar(x0, 0, x0 + w, XH))
    put("l", x0 + w, bar(x0, 0, x0 + w, 740))
    put(".", x0 + w + 10, bar(x0, 0, x0 + w + 10, w + 10))
    put(",", x0 + w + 10, shape((x0 - 20, -90), (x0, w + 10), (x0 + w + 10, w + 10), (x0 + w - 20, -90)))
    for sign, long in zip("-–—", (200, 420, 820)):
        put(sign, 50 + long, bar(50, 230, 50 + long, 230 + t), side=50)
    # brackets
    e = 140 + w
    paren = [white(shape((e, CAP + 60), (e, CAP + 60 - 0.6 * w), (70 + w, CAP + 60 - 0.6 * w, 0), (70 + w, mid), (70 + w, -60 + 0.6 * w, 0), (e, -60 + 0.6 * w), (e, -60), (70, -60, 0), (70, mid), (70, CAP + 60, 0)))]
    paren = [c if _area(c) < 0 else c[::-1] for c in paren]
    out["("], out[")"] = (e + 40, paren), (e + 40, flip(paren, x=(e + 40) / 2))
    # signs of arithmetic: one width, one axis
    wide, y, s = 560 + round(g / 2), 330, 0.8 * t
    l, r = 60, wide - 60
    c = wide / 2
    across, two = bar(l, y - s / 2, r, y + s / 2), [bar(l, y - 70 - s, r, y - 70), bar(l, y + 70, r, y + 70 + s)]
    plus = shape((c - s / 2, y - 220), (c - s / 2, y - s / 2), (l, y - s / 2), (l, y + s / 2), (c - s / 2, y + s / 2), (c - s / 2, y + 220), (c + s / 2, y + 220), (c + s / 2, y + s / 2), (r, y + s / 2), (r, y - s / 2),
                 (c + s / 2, y - s / 2), (c + s / 2, y - 220))
    q = 0.72 * s
    cross_ = shape((l + 60, y - 160 + q), (c - q, y), (l + 60, y + 160 - q), (l + 60 + q, y + 160), (c, y + q), (r - 60 - q, y + 160), (r - 60, y + 160 - q), (c + q, y), (r - 60, y - 160 + q), (r - 60 - q, y - 160), (c, y - q), (l + 60 + q, y - 160))
    less = shape((l, y - s / 2), (l, y + s / 2), (r, y + 200), (r, y + 200 - s), (l + 1.8 * s, y), (r, y - 200 + s), (r, y - 200))
    for sign, contours in {"+": [plus], "−": [across], "=": two, "×": [cross_], "≠": [*two, bar(c - s / 2, y + 90 + s, c + s / 2, y + 170 + s), bar(c - s / 2, y - 170 - s, c + s / 2, y - 90 - s)],
                           "÷": [across, bar(c - s / 2, y + 110, c + s / 2, y + 110 + s), bar(c - s / 2, y - 110 - s, c + s / 2, y - 110)], "<": [less], ">": flip([less], x=c),
                           "±": [[(x, yy + 60, on) for x, yy, on in plus], bar(l, y - 240 - s, r, y - 240)], "≤": [[(x, yy + 60, on) for x, yy, on in less], bar(l, y - 220 - s, r, y - 220)],
                           "≥": [*flip([[(x, yy + 60, on) for x, yy, on in less]], x=c), bar(l, y - 220 - s, r, y - 220)], "≈": [bar(l + 20, y - 80 - s, r, y - 80), bar(l, y + 60, r - 20, y + 60 + s)],
                           "¬": [shape((l, y), (l, y + s), (r, y + s), (r, y - 160), (r - s, y - 160), (r - s, y))]}.items():
        out[sign] = (wide, contours)
    # @: a ring in a ring
    thin = 0.55 * w
    out["@"] = (820 + g, ring(50, -100, 770 + g, 620, thin, thin) + ring(250, 90, 570 + g, 430, thin, thin))
    return out


def _snake(a, b, w, t, lo, hi):
    """The outline of s: two half rings. The curve at its upper left has a node on its slope, as many real ones have."""
    cx, cy, half = (a + b) / 2, (lo + hi) / 2, t / 2
    r = (hi - cy) / 2
    p, q = (cx - K * (cx - a), hi, 0), (a, cy + r + K * (hi - cy - r), 0)
    node = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    lower = shape((cx, cy + half), (b, cy + half, 0), (b, cy - r), (b, lo, 0), (cx, lo), (a, lo), (a, lo + t), (cx, lo + t), (b - w, lo + t, 0), (b - w, cy - r), (b - w, cy - half, 0), (cx, cy - half), (a, cy - half, 0), (a, cy + r))[:-1]
    upper = shape((cx, hi - t), (a + w, hi - t, 0), (a + w, cy + r), (a + w, cy + half, 0), (cx, cy + half))[:-1]
    # clockwise: up the left side, along the top, back along the inside of the upper bow, then down around the lower one
    points = [(a, cy + r, 1), q, (*node, 1), p, (cx, hi, 1), (b, hi, 1), (b, hi - t, 1)] + upper + lower
    return [(round(x), round(y), on) for x, y, on in points]


def _turn(contours, width, height):
    """Turned by half a circle: a d becomes a p."""
    return [[(width - x, height - y, on) for x, y, on in c] for c in contours]


def _area(c):
    return sum(c[i][0] * c[(i + 1) % len(c)][1] - c[(i + 1) % len(c)][0] * c[i][1] for i in range(len(c))) / 2


def marks(w):
    """{code: contours} of the combining marks, centred on x = 0 and set for a letter as high as x."""
    s, d = 0.5 * w, 0.6 * w + 10
    acute = [shape((-70, 580), (0, 720), (s + 30, 720), (-70 + s + 10, 580))]
    roof = [shape((-140, 580), (-0.6 * s, 720), (0.6 * s, 720), (140, 580), (140 - s, 580), (0, 720 - 1.1 * s), (-140 + s, 580))]
    bowl = [white(shape((-120, 710), (-120, 580, 0), (0, 580), (120, 580, 0), (120, 710), (120 - 0.8 * s, 710), (120 - 0.8 * s, 580 + s, 0), (0, 580 + s), (-120 + 0.8 * s, 580 + s, 0), (-120 + 0.8 * s, 710)))]
    hook = [shape((-50, -180), (-50, -145), (10, -145), (10, -100), (-20, -100), (-20, -40), (30 + s, -40), (30 + s, -180))]
    rim = min(s, 45)
    return {0x300: flip(acute, x=0), 0x301: acute, 0x302: roof, 0x30C: flip(roof, y=650),
            0x303: [shape((-130, 600), (-130, 600 + s), (-50, 660 + s), (50, 610 + s), (130, 670 + s), (130, 670), (50, 610), (-50, 660))],
            0x304: [bar(-120, 610, 120, 610 + s)], 0x306: bowl, 0x307: [bar(-d / 2, 600, d / 2, 600 + d)],
            0x308: [bar(-20 - d, 600, -20, 600 + d), bar(20, 600, 20 + d, 600 + d)], 0x30A: ring(-80, 570, 80, 730, rim, rim),
            0x30B: [[(x - 60 - s / 2, y, on) for x, y, on in acute[0]], [(x + 80, y, on) for x, y, on in acute[0]]],
            0x326: [shape((-50, -190), (0, -50), (s + 30, -50), (-50 + s + 10, -190))], 0x327: hook, 0x328: flip(hook, x=0)}


# ------------------------------------------------------------------ a font

def _pen(contours):
    def draw(pen):
        for c in contours:
            start = next(i for i, p in enumerate(c) if p[2])
            c = c[start:] + c[:start]
            pen.moveTo(c[0][:2])
            offs = []
            for x, y, on in c[1:] + c[:1]:
                if not on:
                    offs.append((x, y))
                elif offs:
                    pen.qCurveTo(*offs, (x, y))
                    offs = []
                elif (x, y) != c[0][:2]:
                    pen.lineTo((x, y))
            pen.closePath()
    return draw


def _parts(cp, drawn, known):
    """(base character, [marks]) of an accented letter that is put together, or None."""
    parts = unicodedata.normalize("NFD", chr(cp))
    if len(parts) < 2 or not all(ord(p) in known for p in parts) or any(ord(p) not in MARKS for p in parts[1:]):
        return None
    base = parts[0]
    if base in DOTLESS and not BELOW & set(map(ord, parts[1:])):
        base = chr(DOTLESS[base])
    return base, [ord(p) for p in parts[1:]]


def drawing(w, codes):
    """(widths, shapes, tops) for fontkit.build: glyphs by code point, for a stem of w units."""
    drawn, accents, known = letters(w), marks(w), set(codes)
    drawn.update({c: drawn[twin] for c, twin in TWIN.items() if twin in drawn})
    widths, shapes, tops = {0x20: 240, 0xA0: 240, 0xAD: 300}, {}, {}
    for cp in codes:
        ch = chr(cp)
        if cp in fk.BLANK or _parts(cp, drawn, known):
            continue
        if cp in accents:
            widths[cp], shapes[cp] = 0, _pen(accents[cp])
            continue
        top = XH if ch.islower() else CAP
        advance, contours = drawn[ch] if ch in drawn else comb(ord(TWIN.get(ch, ch)), w, top)
        if ch.isdigit() and cp < 0x80:
            advance, contours = comb(cp * 37, w, CAP, 400 - round(1.5 * (w - 80)))
        widths[cp], shapes[cp], tops[cp] = advance, _pen(contours), top
    for cp in codes:
        parts = _parts(cp, drawn, known)
        if parts:
            base, over = ord(parts[0]), parts[1]
            top = CAP if chr(cp).isupper() else XH
            shift = widths[base] / 2
            shapes[cp] = _composite(base, [(m, shift, 0 if m in BELOW else top - XH) for m in over])
            widths[cp], tops[cp] = widths[base], top
    return widths, shapes, tops


def _composite(base, over):
    def draw(pen):
        pen.addComponent(gname(base), (1, 0, 0, 1, 0, 0))
        for m, dx, dy in over:
            pen.addComponent(gname(m), (1, 0, 0, 1, round(dx), round(dy)))
    return draw


FIGURES = [ord(c) for c in "0123456789"]
CASE = [ord(c) for c in "()-–—¿¡«»"]
LIGATURES = {"f_f_i": "ffi", "f_f_l": "ffl", "f_f": "ff", "f_i": "fi", "f_l": "fl"}
VOWELS = "AEIOUYaeiouyАЕИОУЫЭЮЯаеиоуыэюя"


def features(widths, tops, codes):
    g = lambda text: " ".join(gname(ord(c)) for c in text if ord(c) in codes)
    each = lambda cps, suffix: "".join(f"  sub {gname(c)} by {gname(c)}.{suffix};\n" for c in cps)
    top = [m for m in MARKS if m not in BELOW]
    letter = [cp for cp in codes if unicodedata.category(chr(cp)) in ("Lu", "Ll") and cp in tops and unicodedata.normalize("NFD", chr(cp)) == chr(cp) and chr(cp) not in DOTLESS]
    bases = "".join(f"  pos base {gname(cp)} <anchor {round(widths[cp] / 2)} {tops[cp]}> mark @above <anchor {round(widths[cp] / 2)} 0> mark @below;\n" for cp in [*letter, 0x69, 0x131, 0x456])
    glyphs = [gname(c) for c in codes if c not in MARKS] + [f"{gname(c)}.onum" for c in FIGURES] + [f"{gname(c)}.case" for c in CASE]
    return ("languagesystem DFLT dflt;\nlanguagesystem latn dflt;\nlanguagesystem cyrl dflt;\n"
            f"markClass [{' '.join(map(gname, top))}] <anchor 0 {XH}> @above;\nmarkClass [{' '.join(gname(m) for m in MARKS if m in BELOW)}] <anchor 0 0> @below;\n"
            f"@A = [{g('AАÀÁÂÃÄÅĂĄ')}]; @V = [{g('VWYУ')}]; @T = [{g('TТГ')}]; @o = [{g('oоeеcсdqóöёèéêë')}]; @stop = [{g('.,…')}];\n"
            "feature aalt { feature case; feature onum; } aalt;\n"
            f"feature case {{\n{each(CASE, 'case')}}} case;\nfeature onum {{\n{each(FIGURES, 'onum')}}} onum;\n"
            "feature liga {\n" + "".join(f"  sub {g(parts)} by {lig};\n" for lig, parts in LIGATURES.items()) + "} liga;\n"
            "feature kern {\n  pos @A @V -70;\n  pos @V @A -70;\n  pos @V @o -40;\n  pos @V @stop -90;\n  pos @T @o -60;\n  pos @T @A -65;\n  pos @T @stop -80;\n} kern;\n"
            f"feature mark {{\n{bases}}} mark;\n"
            f"table GDEF {{ GlyphClassDef [{' '.join(glyphs)}], [{' '.join(LIGATURES)}], [{' '.join(map(gname, MARKS))}], ; }} GDEF;\n")


def build(path, family="Sketch Sans", style="Regular", stem=None, **kw):
    """One style of the family. The other arguments are those of fontkit.build."""
    w, codes = stem or STEMS[style], chars()
    widths, shapes, tops = drawing(w, codes)
    extra = {}

    def alternate(name, drawn, top):
        extra[name], shapes[name] = (drawn[0], top), _pen(drawn[1])
    for cp in FIGURES:
        alternate(f"{gname(cp)}.onum", comb(cp * 37 + 7, w, XH, 400 - round(1.5 * (w - 80))), XH)
    for n, cp in enumerate(CASE):
        width, contours = letters(w).get(chr(cp)) or comb(cp, w, CAP)
        alternate(f"{gname(cp)}.case", (width, [[(x, y + 60, on) for x, y, on in c] for c in contours]), CAP)
    for n, lig in enumerate(LIGATURES):
        alternate(lig, comb(0xF100 + n, w, CAP, 500), CAP)
    os2 = dict(usWinAscent=1000, usWinDescent=250, **kw.pop("os2", {}))
    return fk.build(path, family, style, chars=codes, widths=widths, shapes=shapes, extra_glyphs=extra, fea=features(widths, tops, set(codes)), os2=os2, **kw)


def family(folder, styles=("Light", "Regular", "Bold", "Black"), name="Sketch Sans"):
    return [build(os.path.join(folder, f"{name}-{s}.ttf".replace(" ", "")), name, s) for s in styles]


def variable(folder, name="Sketch Sans", instances=("Regular", "Medium", "SemiBold", "Bold")):
    """Regular to Bold in one file."""
    draw = lambda path, style: build(path, name + " VF", style)
    return fk.variable(folder, name, line="", statics=False, master=draw, instances=[(s, {"Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700}[s]) for s in instances])
