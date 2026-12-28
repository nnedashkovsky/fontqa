"""Glyphs that hold the wrong thing (category C): an accent of the neighbour, a name of another letter, no advance width.

Nothing here is a matter of taste: è drawn as é is a wrong letter in every text.
"""

import unicodedata
from collections import defaultdict

from fontTools import agl

from . import Hit, check, sfnt
from .. import family
from ..figures import CANDIDATES, place, row
from ..fontview import glyph_label

COMPOSED = 0x2000    # letters with accents live below: Latin, Greek, Cyrillic, Vietnamese, polytonic Greek
# marks that a font may draw alike: cedilla and comma below, acute and tonos, acute and the vertical tick
ALIKE = [{0x327, 0x326}, {0x301, 0x384}, {0x301, 0x30D}, {0x342, 0x303}, {0x342, 0x302}, {0x342, 0x311}, {0x313, 0x315}]


def _composed(v):
    """{base: [(marks, glyph)]} of the encoded letters that Unicode takes apart into a base and marks."""
    out = defaultdict(list)
    for cp, name in sorted(v.cmap.items()):
        if cp < COMPOSED:
            parts = unicodedata.normalize("NFD", chr(cp))
            if len(parts) > 1 and unicodedata.category(parts[0])[0] == "L":
                out[parts[0]].append((tuple(map(ord, parts[1:])), name))
    return out


def _alike(a, b):
    return len(a) == len(b) and all(x == y or any({x, y} <= pair for pair in ALIKE) for x, y in zip(a, b))


def _mark_names(marks):
    return " + ".join(unicodedata.name(chr(m), f"U+{m:04X}").replace("COMBINING ", "").replace(" ACCENT", "").lower() for m in marks)


@check(id="glyphs.mixed_up", category="C", scope="file", applies=sfnt,
       confirm=lambda vs: f"accented letters of {len({v.label() for v in vs})} styles: each has its own drawing",
       title="Letters are not mistaken for each other",
       classification="Glyphs / Accents and names / One letter in the place of another",
       what="no two accented letters of one base have the same drawing, no accented letter is drawn without its accent, and no glyph has "
            "the name of another character than the one that leads to it",
       basis="Copying a glyph and forgetting to change the accent, or swapping two code points, puts a wrong letter into every text. "
             "Nothing crashes, so nobody notices until it is printed.",
       fix="Put the right accent into the listed letters; where the name and the code disagree, look at the drawing to see which is right.",
       severity="high", symptoms=("All applications: another letter is shown than the one typed",))
def mixed_up(v):
    bare, same, by_design = [], [], defaultdict(list)
    for base, letters in _composed(v).items():
        glyph = v.cmap.get(ord(base))
        root = family.digest(v, glyph) if glyph else 0
        seen = {}
        for marks, name in letters:
            d = family.digest(v, name)
            if not d:
                continue
            if d == root:
                bare.append((base, marks, name, glyph))
                continue
            for other_marks, other in seen.get(d, []):
                if not _alike(marks, other_marks):
                    by_design[frozenset((marks, other_marks))].append((base, marks, name, other_marks, other))
                    break
            seen.setdefault(d, []).append((marks, name))
    drawn_alike = []
    for pair, rows in by_design.items():
        # the same two marks alike over several letters: that is how this font draws them
        (drawn_alike if len({r[0] for r in rows}) > 1 else same).extend(rows)
    if bare:
        names = [n for _, _, n, _ in bare]
        mapped = all(n == g for _, _, n, g in bare)  # the cmap itself leads to the plain letter: a stopgap somebody chose
        yield Hit(key="accented letters without their accent", measured=f"{len(bare)} letters", expected="the letter with its accent", names=names,
                  glyphs=[f"{glyph_label(v, n) if n != g else _code(base, marks)}: drawn as {base}" for base, marks, n, g in bare],
                  action="confirm" if mapped else None, severity="medium" if mapped else None,
                  places=[row([g, n], odd=[n]) for _, _, n, g in bare[:CANDIDATES] if g and g != n],
                  summary=f"{_chars(bare)}: drawn without the accent")
    if same:
        yield Hit(key="one drawing for two letters", measured=f"{len(same)} pairs", expected="a drawing for each", names=[n for _, _, n, _, _ in same],
                  glyphs=[f"{glyph_label(v, n)} = {glyph_label(v, o)}" for _, _, n, _, o in same],
                  places=[row([o, n], odd=[n]) for _, _, n, _, o in same[:CANDIDATES] if o != n],
                  summary="; ".join(_one_drawing(*pair) for pair in same[:4]) + (f" and {len(same) - 4} more" if len(same) > 4 else ""))
    if drawn_alike:
        pairs = sorted({f"{_mark_names(a)} = {_mark_names(b)}" for a, b in (sorted(p) for p, rows in by_design.items() if len({r[0] for r in rows}) > 1)})
        yield Hit(key="two accents drawn alike", measured="; ".join(pairs), expected="accents that differ", action="ok", severity="low",
                  names=[n for _, _, n, _, _ in drawn_alike], glyphs=[f"{glyph_label(v, n)} = {glyph_label(v, o)}" for _, _, n, _, o in drawn_alike],
                  summary=f"{'; '.join(pairs[:3])}: these accents look the same in this font")
    yield from _names_against_codes(v)


def _one_drawing(base, marks, name, other_marks, other):
    """Which of the two is wrong: the one that should have more accents; of è and é the drawing alone does not tell."""
    a, b = _code(base, marks), _code(base, other_marks)
    if len(marks) == len(other_marks):
        return f"{b} and {a} have one drawing"
    return f"{a} is drawn as {b}" if len(marks) > len(other_marks) else f"{b} is drawn as {a}"


def _code(base, marks):
    return unicodedata.normalize("NFC", base + "".join(map(chr, marks)))


def _chars(rows, most=8):
    said = [_code(r[0], r[1]) for r in rows]
    return ", ".join(said[:most]) + (f" and {len(said) - most} more" if len(said) > most else "")


# characters that share one glyph, or take each other's name, by custom
CUSTOM = [{0x394, 0x2206}, {0x3A9, 0x2126}, {0x3BC, 0xB5}, {0x162, 0x21A}, {0x163, 0x21B}, {0x2D, 0xAD, 0x2010, 0x2011, 0x2212}, {0x20, 0xA0}, {0x2C9, 0xAF, 0x304},
          {0xB7, 0x2219, 0x2022, 0x387, 0x2D9}, {0x2044, 0x2215, 0x2F}, {0x110, 0xD0, 0x189}, {0x7C, 0x2223}, {0x3C0, 0x1D6D1}]
SIGNS = {*range(0x2010, 0x2060), *range(0x20A0, 0x20C1), *range(0x2100, 0x2200), *range(0x2200, 0x2270)}


def _names_against_codes(v):
    codes = defaultdict(set)
    for cp, name in v.cmap.items():
        codes[name].add(cp)
    odd = []
    for name, cps in codes.items():
        if "." in name or "_" in name or not all(c < 0x530 or c in SIGNS for c in cps):
            continue
        said = agl.toUnicode(name)
        if len(said) != 1 or ord(said) in cps or said in "‾Ⅎ" or name == "radicalex" or not (ord(said) < 0x530 or ord(said) in SIGNS):
            continue
        if any(unicodedata.category(chr(c)) in ("Mn", "Lm", "Sk") for c in cps) or any(ord(said) in w and cps & w for w in CUSTOM):
            continue
        if any(unicodedata.normalize("NFKD", chr(c)) == unicodedata.normalize("NFKD", said) for c in cps):
            continue
        odd.append((name, said, min(cps)))
    if not odd:
        return
    claimed = {ord(said) for _, said, _ in odd}
    swapped = [o for o in odd if o[2] in claimed]  # its character is named by another glyph on this list
    for key, rows, action, severity, text in (("letters in each other's place", swapped, None, None, "in each other's place"),
                                              ("a name of another character", [o for o in odd if o not in swapped], "confirm", "medium", "named after another character")):
        if rows:
            told = lambda o: f"{o[0]} is the name of {o[1]}, but it is typed as {chr(o[2])}"
            yield Hit(key=key, measured=f"{len(rows)} glyphs", expected="a name that fits the character", action=action, severity=severity, names=[n for n, _, _ in rows],
                      glyphs=[told(o) for o in rows], places=[place(n, note=f"typed as {chr(cp)}") for n, _, cp in rows[:CANDIDATES]],
                      summary=f"{len(rows)} glyph{'s' if len(rows) != 1 else ''} {text}: " + "; ".join(map(told, rows[:3])) + (f" and {len(rows) - 3} more" if len(rows) > 3 else ""))


# no width by nature although not marks: Hangul vowels and finals that join, Arabic forms of marks, the paragraphos between two lines
JOINING = {0x2E0F, 0x2E10, 0x2E11, *range(0x1160, 0x1200), *range(0xD7B0, 0xD7FC), *range(0xFC5E, 0xFC64), *range(0xFCF2, 0xFCF5), *range(0xFE70, 0xFE80), *range(0x1D165, 0x1D1AE)}


@check(id="glyphs.zero_width", category="C", scope="file", applies=sfnt,
       title="Letters have an advance width that fits them",
       classification="Glyphs / Widths / No width, a runaway width",
       what="no letter, figure, punctuation mark or symbol that has a drawing has the advance width 0, and no glyph has more than two ems of empty "
            "space beside its drawing",
       basis="The next letter is set on top of a glyph without a width, and far away from one whose width ran off. Only combining marks and "
             "joining forms have none by nature.",
       fix="Give the listed glyphs their width again.", severity="high",
       symptoms=("All applications: the next letter is printed over this one, or a hole as wide as a word opens after it",))
def zero_width(v):
    w, em = v.widths, v.facts["metrics"]["upm"] or 1000
    gaps = {n: max(b[0], w[n] - b[2]) / em for n in v.glyph_order if w.get(n, 0) > 2 * em and (b := v.bounds(n))}
    gaps = {n: gap for n, gap in gaps.items() if gap > 2}
    if gaps and len(gaps) <= max(1, 0.1 * len(v.glyph_order)):  # more is how the font is meant
        order = sorted(gaps, key=lambda n: -gaps[n])
        yield Hit(key="widths far beyond the drawing", measured=f"up to {max(gaps.values()):.0f} ems of empty space", expected="a width that fits the drawing", names=order,
                  glyphs=[f"{glyph_label(v, n)}: {w[n]} wide, " + (f"which is {w[n] - 0x10000} written without its sign" if w[n] > 0x7FFF else f"{gaps[n]:.0f} ems of it empty") for n in order],
                  places=[place(n, {"adv": w[n]}, note=f"width {w[n]}") for n in order[:CANDIDATES]],
                  summary=f"{len(order)} glyph{'s have' if len(order) != 1 else ' has'} a width far beyond the drawing: up to {max(gaps.values()):.0f} ems of empty space")
    kinds = {}
    for cp, name in sorted(v.cmap.items()):
        if not w.get(name, 1):
            kinds.setdefault(name, set()).add("" if cp in JOINING else unicodedata.category(chr(cp)))
    bad = [n for n, found in kinds.items() if all(k and k[0] in "LNPS" and k not in ("Lm", "Sk") for k in found) and v.bounds(n)]
    if bad:
        said = [chr(v.char_of(n)) for n in bad]
        signs = not any(unicodedata.category(c)[0] in "LN" or c.isascii() for c in said)  # a rare sign may stand over its neighbour on purpose
        yield Hit(key="signs without a width" if signs else "letters without a width", measured=f"{len(bad)} glyphs", expected="a width", names=bad, glyphs=[glyph_label(v, n) for n in bad],
                  action="confirm" if signs else None, severity="medium" if signs else None,
                  places=[place(n, {"adv": 0}, note="width 0") for n in bad[:CANDIDATES]],
                  summary=f"{', '.join(said[:8])}{f' and {len(said) - 8} more' if len(said) > 8 else ''}: no advance width, the next letter lands on top")


@check(id="glyphs.bearings", category="C", scope="outline", applies=lambda v: v.facts.get("outline") == "glyf" and not v.variable and not v.is_source,
       title="Stored side bearings match the outlines",
       classification="Glyphs / Side bearings / hmtx against glyf",
       what="in TrueType fonts the left side bearing in hmtx equals the leftmost point of the glyph (a font that does not promise it, head.flags "
            "bit 1, is asked about when only a few glyphs differ)",
       basis="Renderers place a TrueType glyph by its stored bearing: where it is wrong, the glyph is drawn to the side of its place. Editors "
             "write it anew at every export; scripts that move outlines in a finished font may forget it.",
       fix="Export the font again, or let fontTools recalculate hmtx.", severity="medium", symptoms=("Some applications: single letters stand too close to one side",))
def bearings(v):
    promised = bool(v.font["head"].flags & 2)  # x = 0 is the left side bearing point
    glyf, metrics = v.font["glyf"], v.font["hmtx"].metrics
    bad = []
    for name in v.glyph_order:
        g = glyf[name]
        if g.numberOfContours and name in metrics and abs(metrics[name][1] - g.xMin) > 1 and not (g.isComposite() and any(c.flags & 0x200 for c in g.components)):
            bad.append((name, metrics[name][1], g.xMin))
    if bad and (promised or len(bad) <= 0.05 * len(v.glyph_order)):
        yield Hit(key="side bearing against the outline", action=None if promised else "confirm", severity=None if promised else "low", measured=f"{len(bad)} glyphs", expected="hmtx equals the outline", names=[n for n, _, _ in bad],
                  glyphs=[f"{glyph_label(v, n)}: hmtx {a}, outline {b}" for n, a, b in bad], places=[place(n, {"adv": v.widths[n]}, note=f"hmtx {a}, outline {b}") for n, a, b in bad[:CANDIDATES]],
                  summary=f"{len(bad)} glyph{'s' if len(bad) != 1 else ''}: the left side bearing in hmtx is not that of the outline")
