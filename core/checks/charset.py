"""Character set, glyphs and widths (category C).

Coverage itself (Adobe Latin 1–5 per style) is not an issue and goes to the
Coverage sheet; the checks here are about consistency and about glyphs that
would misbehave: a mapped character with no outline, marks with width, spaces
of different widths, and widths that differ by a unit or two between weights —
the ◆ 1001 vs 1000 case in RT's report.
"""

import json
import os
import unicodedata
from collections import Counter, defaultdict

from . import Hit, NotAsked, check, families, files_of, sfnt, static
from .. import limits
from ..figures import CANDIDATES, place, row
from ..fontview import glyph_label, is_blank_codepoint

EVERYDAY_MARKS = {0x300, 0x301, 0x302, 0x303, 0x304, 0x306, 0x307, 0x308, 0x309, 0x30A, 0x30B, 0x30C, 0x31B, 0x323, 0x326, 0x327, 0x328}
STORE_SET = "Western European (cp1252)"
CURRENCIES = (0x24, 0x20AC, 0xA3, 0xA5, 0xA2)


def charsets():
    """{name: set of code points} (core/charsets.py)."""
    from .. import charsets as cs
    return cs.sets()


def cp_label(cp):
    ch = chr(cp)
    shown = ch if unicodedata.category(ch)[0] not in "CZM" else ""
    return f"U+{cp:04X}{' ' + shown if shown else ''}"


@check(id="charset.family_same", category="C", scope="family",
       title="Every style has the same character set",
       classification="Character set / Family / Same codepoints",
       what="within a family and lineage, all styles map the same codepoints",
       basis="Text switches styles mid-paragraph; a missing character falls back to another font. "
             "MyFonts requires identical character sets across a family.",
       fix="Add the missing glyphs to the styles that lack them, or document the difference "
           "(e.g. a Display sub-family with a smaller set).", severity="medium", action="confirm")
def family_same(group):
    if len(group) < 2:
        raise NotAsked
    sets = {v.rel: set(v.cmap) for v in group}
    union = set().union(*sets.values())
    by_missing = defaultdict(list)
    for v in group:
        missing = frozenset(union - sets[v.rel])
        if missing:
            by_missing[missing].append(v)
    for missing, vs in by_missing.items():
        ms = sorted(missing)
        yield Hit(key=f"{len(ms)} codepoints missing in some styles", files=files_of(vs),
                  measured=f"{len(ms)} codepoints the other styles have", expected="same set",
                  glyphs=[cp_label(c) for c in ms[:60]] + (["…"] if len(ms) > 60 else []),
                  summary=f"{len(vs)} style{'s lack' if len(vs) != 1 else ' lacks'} {len(ms)} character{'s' if len(ms) != 1 else ''} the rest of the family has")


# one case in practice: formulas, old encodings, letters that never begin or never end a word
ONE_CASE = set("ƒµªºßẞıȷſŉĸ")
SCRIPTS_WITH_CASE = {"Latin": lambda c: c < 0x180 or 0x218 <= c < 0x21C or 0x1E00 <= c < 0x1F00,
                     "Cyrillic": lambda c: 0x400 <= c < 0x460 or 0x490 <= c < 0x4C0 or 0x4D0 <= c < 0x500, "Greek": lambda c: 0x386 <= c < 0x3CF}


def _other_case(c):
    ch = chr(c)
    o = ch.lower() if ch.isupper() else ch.upper()
    return ord(o) if len(o) == 1 and o != ch and ch not in ONE_CASE and o not in ONE_CASE else None


@check(id="charset.case_pairs", category="C", scope="file", applies=sfnt,
       confirm=lambda vs: f"capitals and small letters go in pairs in {len(vs)} fonts",
       title="Every letter has both cases",
       classification="Character set / Letters / Capital and small",
       what="in a script that has both cases, no capital is without its small letter and no small letter without its capital",
       basis="A name at the start of a sentence, a heading in capitals: the missing half comes from another font. In a drawn alphabet a single "
             "gap is a slip; alphabets with one case only are left alone.",
       fix="Draw the other case, or take the lone letter out.", severity="low", action="confirm",
       symptoms=("All applications: one letter of a heading in capitals comes from another font",))
def case_pairs(v):
    for script, inside in SCRIPTS_WITH_CASE.items():
        letters = {c: o for c in v.cmap if inside(c) and (o := _other_case(c)) and inside(o)}
        lone = sorted(c for c, o in letters.items() if o not in v.cmap)
        pairs = (len(letters) - len(lone)) // 2
        if lone and pairs >= 10 and len(lone) <= pairs:  # fewer pairs: signs of formulas, or an alphabet of one case
            shown = ", ".join(f"{chr(c)} without {chr(letters[c])}" for c in lone[:6]) + (f" and {len(lone) - 6} more" if len(lone) > 6 else "")
            yield Hit(key=f"{script}: letters with one case", measured=f"{len(lone)} of {len(letters)} letters", expected="both cases", names=[v.cmap[c] for c in lone],
                      glyphs=[f"{cp_label(c)}: no {cp_label(letters[c])}" for c in lone], summary=f"letters with one case only: {shown}")


def _latin_text(v):
    """A font meant for Latin text: both alphabets are there, and it is not an East Asian font, whose Latin is a companion."""
    have = v.cmap
    scripts = v.facts["glyphs"]["scripts"]
    return sfnt(v) and all(c in have and c + 0x20 in have for c in range(0x41, 0x5B)) \
        and sum(scripts.get(s, 0) for s in ("Hani", "Hira", "Kana", "Hang", "Bopo")) < 500


@check(id="charset.store_minimum", category="C", scope="file", applies=_latin_text,
       title="Western European minimum for stores",
       classification="Character set / Store minimum / Western European",
       what="every printable Windows-1252 character, including $ € £ ¥ ¢",
       basis="MyFonts validates a Western European minimum with the five currency signs; "
             "Windows-1252 is the closest public definition.",
       fix="Add the missing characters before submitting to stores.", severity="low", action="confirm")
def store_minimum(v):
    have = set(v.cmap)
    missing = sorted(charsets()[STORE_SET] - have)
    if missing:
        cur = [c for c in CURRENCIES if c not in have]
        yield Hit(key=f"Western European set incomplete", measured=f"{len(missing)} missing"
                  + (f", currencies: {' '.join(chr(c) for c in cur)}" if cur else ""),
                  expected="all 218 printable Windows-1252 characters", severity="medium" if cur else None,
                  glyphs=[cp_label(c) for c in missing],
                  summary=f"{len(missing)} Western European characters missing"
                  + (f" (incl. {' '.join(chr(c) for c in cur)})" if cur else ""))


@check(id="glyphs.notdef", category="C", scope="outline", applies=sfnt,
       title=".notdef is first and visible",
       classification="Glyphs / .notdef / Position and outline",
       what="glyph 0 is .notdef and has an outline",
       basis="OpenType spec: glyph 0 is shown for missing characters; an empty one hides them.",
       fix="Keep .notdef first and draw a box in it.", severity="medium")
def notdef(v):
    order = v.glyph_order
    # glyph 0 is .notdef whatever its name; fonts without glyph names call it glyph0 or glyph00000
    if not order or (order[0] != ".notdef" and not (order[0].startswith("glyph") and not order[0][5:].strip("0"))):
        yield Hit(key=".notdef not first", measured=order[0] if order else "no glyphs", expected=".notdef",
                  summary=f"glyph 0 is {order[0] if order else 'missing'}")
    elif v.bounds(order[0]) is None:
        yield Hit(key=".notdef empty", measured="no outline", expected="a visible box",
                  summary=".notdef has no outline", severity="low", action="confirm")


def language_view(v):
    """Language coverage of one font, computed once: marks positioned by GPOS let a base and its accent stand for a letter."""
    from .. import languages
    compose = "mark" in ((v.facts.get("layout") or {}).get("GPOS") or {}).get("features", [])
    return v._memo(("languages", compose), lambda: languages.coverage(v.cmap, compose))


@check(id="charset.languages_almost", category="C", scope="file", applies=sfnt,
       title="Languages one step away",
       classification="Character set / Languages / Almost supported",
       what="no language with a million speakers or more is short of just one to three letters",
       basis="Unicode CLDR lists the letters each language needs in everyday writing; a font that has "
             "all but a few of them is usually one design session away from supporting it.",
       fix="Add the missing letters if you want the language supported, or leave it out of what you promise.",
       severity="low", action="ok")
def languages_almost(v):
    from .. import languages
    near = [a for a in language_view(v)["almost"] if a["lang"]["speakers"] >= languages.ALMOST_MIN_SPEAKERS]
    if near:
        near.sort(key=lambda a: -a["lang"]["speakers"])
        yield Hit(key="languages one step away", expected="none, or the letters added",
                  measured=f"{len(near)} languages: " + ", ".join(f"{a['lang']['name']} ({a['letters']})" for a in near[:8])
                  + (" …" if len(near) > 8 else ""),
                  glyphs=[f"{a['lang']['name']}: add {' '.join(a['missing'])}" for a in near],
                  summary=f"{len(near)} languages are one to three letters short")


@check(id="glyphs.empty_mapped", category="C", scope="outline", applies=sfnt,
       title="Encoded characters have outlines",
       classification="Glyphs / Outlines / Empty glyphs",
       what="every encoded character except spaces and controls has an outline",
       basis="An empty glyph for a visible character prints nothing and blocks fallback to another font.",
       fix="Draw the glyph or remove its Unicode value.", severity="high",
       symptoms=("All applications: typed characters disappear; nothing is printed and no fallback font is used",))
def empty_mapped(v):
    empty, names = [], []
    seen = set()
    for cp, name in sorted(v.cmap.items()):
        if name in seen or is_blank_codepoint(cp):
            continue
        seen.add(name)
        if v.bounds(name) is None:
            empty.append(glyph_label(v, name))
            names.append(name)
    if empty:
        draft = v.is_source  # a source may be on its way: an empty glyph is a question there
        yield Hit(key="encoded glyphs without outline", measured=f"{len(empty)} glyphs", expected="outlines",
                  glyphs=empty, names=names, summary=f"{len(empty)} encoded glyphs have no outline" + (" (not drawn yet?)" if draft else ""),
                  action="confirm" if draft else None, severity="medium" if draft else None)


@check(id="glyphs.spaces", category="C", scope="file", applies=sfnt,
       title="Space widths",
       classification="Glyphs / Spaces / Widths",
       what="space and no-break space are equally wide; the space is narrower than the letter n and wider than a fifth of it; zero-width "
            "characters have width 0; figure space equals the zero digit",
       basis="Unicode: U+00A0 is a space of the same width that does not break; U+200B…200D, U+2060, "
             "U+FEFF are zero-width; U+2007 is the width of a tabular digit.",
       fix="Set the widths (or make U+00A0 a component of space).", severity="medium")
def spaces(v):
    w, cmap = v.widths, v.cmap
    if 0x20 in cmap and 0xA0 in cmap and w[cmap[0x20]] != w[cmap[0xA0]]:
        yield Hit(places=[row([cmap[0x20], cmap[0xA0]], odd=[cmap[0xA0]])], names=[cmap[0xA0]], key="no-break space ≠ space", measured=f"space {w[cmap[0x20]]}, nbspace {w[cmap[0xA0]]}",
                  expected="equal", summary=f"space {w[cmap[0x20]]} vs no-break space {w[cmap[0xA0]]}")
    n = w.get(cmap.get(0x6E), 0)
    if 0x20 in cmap and n and not v.style.get("fixed_pitch") and not 0.2 * n <= w[cmap[0x20]] <= 1.05 * n:
        space = w[cmap[0x20]]
        yield Hit(places=[row([cmap[0x6E], cmap[0x20], cmap[0x6E]], odd=[cmap[0x20]])], names=[cmap[0x20]], key="an unusual word space", measured=f"space {space}, n {n}",
                  expected="narrower than n, wider than a fifth of it", action="confirm", summary=f"the word space is {'wider than the letter n' if space > n else 'very narrow'}: {space}, n is {n}")
    wide = [f"{cp_label(cp)} {w[cmap[cp]]}" for cp in (0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF)
            if cp in cmap and w[cmap[cp]] != 0]
    if wide:
        yield Hit(key="zero-width characters have width", measured=", ".join(wide), expected="0",
                  summary="zero-width characters have width: " + ", ".join(wide), severity="low",
                  action="ok")  # Chromium 159 and CoreText give them no width whatever the font says (measured 2026-12-27)
    if 0x2007 in cmap and 0x30 in cmap:
        from .layout import feature_single_map
        zero = feature_single_map(v.font, "tnum").get(cmap[0x30], cmap[0x30])
        if w[cmap[0x2007]] != w[zero]:
            yield Hit(places=[row([zero, cmap[0x2007]], odd=[cmap[0x2007]])], names=[cmap[0x2007]], key="figure space ≠ tabular zero", measured=f"figure space {w[cmap[0x2007]]}, {zero} {w[zero]}",
                      expected=str(w[zero]), summary=f"figure space {w[cmap[0x2007]]} is not as wide as the tabular zero ({w[zero]})",
                      severity="low", action="confirm")


@check(id="glyphs.mark_widths", category="C", scope="file", applies=sfnt,
       title="Combining marks have zero width",
       classification="Glyphs / Marks / Advance width",
       what="combining marks (Unicode Mn) and GDEF mark glyphs have advance width 0",
       basis="A combining mark with width pushes the next letter away when the mark is typed after its base.",
       fix="Set the width of combining marks to 0 (Glyphs: the '*comb' glyphs).", severity="medium",
       symptoms=("macOS applications: decomposed accents (base + combining mark) leave a gap after the letter; Chrome closes it",))
def mark_widths(v):
    w = v.widths
    # a glyph is a combining mark if a nonspacing (Mn) character maps to it, or if GDEF says so and no
    # ordinary character does: breve, caron, grave… (U+02D8, U+02C7, U+0060) are spacing accents, typed alone, and keep their width
    mn, spacing = {}, set()
    for cp, name in v.cmap.items():
        if unicodedata.category(chr(cp)) == "Mn":
            mn.setdefault(name, cp)
        else:
            spacing.add(name)
    marks = dict(mn)
    if "GDEF" in v.font and v.font["GDEF"].table.GlyphClassDef:
        for g, c in v.font["GDEF"].table.GlyphClassDef.classDefs.items():
            if c == 3 and g not in spacing:
                marks.setdefault(g, None)
    wide = sorted(g for g in marks if w.get(g, 0) != 0)
    if wide:
        def label(g):  # the combining code point that points at the glyph, not the first one it is mapped to
            cp = marks[g]
            return f"{g} (U+{cp:04X})" if cp else g
        # Fix is for marks that living languages type; a rare one, or one without a code point, is worth a look.
        # a unit or two is a slip nobody sees; in a monospaced font marks are as wide as everything else on purpose
        slight = max(w[g] for g in wide) < 0.01 * v.facts["metrics"]["upm"] or bool(v.style.get("fixed_pitch")) \
            or not any(marks[g] in EVERYDAY_MARKS for g in wide)
        yield Hit(action="confirm" if slight else None, severity="low" if slight else None,
                  key="marks with width", measured=f"{len(wide)} marks", expected="width 0",
                  glyphs=[f"{label(g)} {w[g]}" for g in wide], names=wide,
                  places=[place(g, {"adv": w[g]}, note=f"width {w[g]}") for g in sorted(wide, key=lambda g: (marks[g] not in EVERYDAY_MARKS, marks[g] or 0x110000, g))[:CANDIDATES]],
                  summary=f"{len(wide)} combining marks have a non-zero width")


@check(id="glyphs.tabular", category="C", scope="file", applies=sfnt,
       title="Tabular figures are tabular",
       classification="Glyphs / Figures / Tabular widths",
       what="with a tnum feature, the figures it produces share one width; without it, seven or more figures of one width are not joined by one "
            "that is a few units off",
       basis="Tables and prices align only when every tabular figure has the same advance.",
       fix="Give all tabular figures (and their variants) the same width.", severity="medium")
def tabular(v):
    if "tnum" not in ((v.facts.get("layout") or {}).get("GSUB") or {}).get("features", []):
        yield from _almost_tabular(v)
        return
    from .layout import feature_single_map
    digits = [v.cmap[c] for c in range(0x30, 0x3A) if c in v.cmap]
    tnum = feature_single_map(v.font, "tnum")
    outs = [tnum.get(g, g) for g in digits]
    widths = Counter(v.widths[g] for g in outs)
    if len(widths) > 1:
        yield Hit(key="tnum figures differ in width", measured=", ".join(f"{w}×{n}" for w, n in widths.items()),
                  expected="one width", glyphs=[f"{g} {v.widths[g]}" for g in outs], names=outs,
                  places=[row(outs, odd=[g for g in outs if v.widths[g] != widths.most_common(1)[0][0]])],
                  summary="figures produced by tnum have different widths")


def _almost_tabular(v):
    """Without tnum the plain figures say what they are: seven or more of one width and the rest off by a little were meant to be equal."""
    digits = [v.cmap[c] for c in range(0x30, 0x3A) if c in v.cmap]
    if len(digits) < 10:
        return
    common, n = Counter(v.widths[g] for g in digits).most_common(1)[0]
    odd = [g for g in digits if v.widths[g] != common]
    if odd and n >= 7 and max(abs(v.widths[g] - common) for g in odd) <= 0.03 * v.facts["metrics"]["upm"]:
        yield Hit(key="figures almost of one width", measured=", ".join(f"{glyph_label(v, g)} {v.widths[g]}" for g in odd), expected=f"{common}, as the other {n}",
                  glyphs=[f"{glyph_label(v, g)} {v.widths[g]}" for g in odd], names=odd, places=[row(digits, odd=odd)], action="confirm",
                  summary=f"{', '.join(chr(v.char_of(g)) for g in odd)}: {'a width' if len(odd) == 1 else 'widths'} a little off the {common} of the other figures")


@check(id="widths.near_equal", category="C", scope="family", applies=static,
       title="Widths that should match across styles differ by a unit or two",
       classification="Character widths / Family / Near-equal widths",
       what="a glyph whose width is the same in most styles is not off by 1–2 units in a few",
       basis="Such widths are almost always meant to be equal (fixed-width symbols, tabular figures); "
             "A typical case: ◆◇ at 1001 instead of 1000 in some weights.",
       fix="Set the odd widths to the common value in the source.", severity="low", action="confirm")
def near_equal(group):
    rows = [[v for v in group if sfnt(v) and v.italic == italic] for italic in (False, True)]
    if max(map(len, rows)) < 3:
        raise NotAsked
    for row in rows:
        yield from _near_equal(row)


def _style_label(v):
    sub = v.subfamily
    return sub if len(sub) > 1 and sub.isprintable() else os.path.basename(v.rel)


def _near_equal(group):
    if len(group) < 3:
        return
    common_names = set.intersection(*(set(v.widths) for v in group))
    odd_files, glyphs, names, places = set(), [], [], []
    most = limits.of(group[0], "widths.near_equal")
    for name in sorted(common_names):
        vals = Counter(v.widths[name] for v in group)
        if len(vals) == 1 or max(vals) - min(vals) > most:
            continue
        # the expected width: the most common one; on a tie, the rounder number (1000 over 1001)
        top = max(vals, key=lambda w: (vals[w], w % 10 == 0, w % 2 == 0, -w))
        n = vals[top]
        if n < 0.4 * len(group):
            continue
        bad = [v for v in group if v.widths[name] != top]
        odd_files.update(v.rel for v in bad)
        names.append(name)
        if len(places) < CANDIDATES:
            places.append(place(name, {"adv": bad[0].widths[name]}, file=bad[0].rel,
                                note=f"{bad[0].widths[name]} in {_style_label(bad[0])}, {top} in {n} other style{'s' if n != 1 else ''}"))
        glyphs.append(f"{glyph_label(group[0], name)}: {top} in {n}, " +
                      ", ".join(f"{v.widths[name]} in {_style_label(v)}" for v in bad[:8]) +
                      (f" … ({len(bad)} styles)" if len(bad) > 8 else ""))
    if glyphs:
        by = "1 unit" if most < 2 else f"1–{most:g} units"
        yield Hit(key=f"widths off by {by}", files=sorted(odd_files), measured=f"{len(glyphs)} glyphs",
                  expected="the common width", glyphs=glyphs, names=names, places=places,
                  summary=f"{len(glyphs)} glyphs are {by} off the width they have in the other styles")


def _twin_of(cp):
    """The character this one canonically decomposes to, when that is a single character (Ohm -> Omega, the
    compatibility ideographs -> the unified ones). Unicode normalizes the first to the second."""
    d = unicodedata.decomposition(chr(cp))
    if d and not d.startswith("<") and " " not in d:
        return int(d, 16)
    return None


def _drawing(v, name):
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    pen = DecomposingRecordingPen(v.glyph_set)
    v.glyph_set[name].draw(pen)
    return pen.value


def _same_drawing(a, b, tol=1.0):
    if len(a) != len(b):
        return False
    for (op1, pts1), (op2, pts2) in zip(a, b):
        if op1 != op2 or len(pts1) != len(pts2):
            return False
        for p, q in zip(pts1, pts2):
            if p is None or q is None:
                if p is not q:
                    return False
            elif abs(p[0] - q[0]) > tol or abs(p[1] - q[1]) > tol:
                return False
    return True


@check(id="glyphs.canonical_twins", category="C", scope="file", applies=sfnt,
       title="Characters that normalize to another look like it",
       classification="Glyphs / Compatibility characters / Canonical equivalents",
       what="Ohm sign, Angstrom sign, Kelvin sign, compatibility ideographs and the like are drawn like the character they normalize to",
       basis="Unicode normalization replaces such a character by its equivalent, so text that went through it shows the "
             "equivalent's glyph; a different drawing is seen only in text that was not normalized (usually intended).",
       fix="Give the twin the same outline and width as its equivalent (in Glyphs: make it a component of it), or keep the difference on purpose.",
       severity="low", action="confirm")
def canonical_twins(v):
    cmap, width = v.cmap, v.widths
    differ, names, places = [], [], []
    for cp in sorted(cmap):
        twin = _twin_of(cp)
        if twin is None or twin not in cmap or is_blank_codepoint(cp):
            continue
        a, b = cmap[cp], cmap[twin]
        if a == b:
            continue
        reasons = []
        if width.get(a) != width.get(b):
            reasons.append(f"width {width.get(a)} against {width.get(b)}")
        if not _same_drawing(_drawing(v, a), _drawing(v, b)):
            reasons.append("another outline")
        if reasons:
            names.append((a, b))
            if len(places) < CANDIDATES:
                places.append(place(a, twin=b, note=", ".join(reasons)))
            differ.append(f"{glyph_label(v, a)} against {glyph_label(v, b)}: {', '.join(reasons)}")
    if differ:
        yield Hit(key="twins differ from their equivalent", measured=f"{len(differ)} characters", expected="the same drawing",
                  glyphs=differ, names=names, places=places, summary="1 character is drawn differently from the one it normalizes to" if len(differ) == 1 else f"{len(differ)} characters are drawn differently from the ones they normalize to")


NEARLY = 0.01  # a set is nearly complete when at most 1 % of it is missing


@check(id="charset.nearly_complete", category="C", scope="file", applies=sfnt,
       title="Character sets are complete or clearly not meant",
       classification="Character set / Named sets / Nearly complete",
       what="no named character set lacks only a few of its characters",
       basis="A font that has 99 % of a set was drawn for it; the few that are missing are usually forgotten, and text in "
             "that encoding shows them in another font.",
       fix="Add the characters, or leave the set out of what you promise.", severity="low", action="confirm",
       symptoms=("All applications: single characters of a text come from another font",))
def nearly_complete(v):
    from .. import charsets as cs
    db, have, near = cs.database(), frozenset(v.cmap), {}
    for name, cps in db["sets"].items():
        if name == STORE_SET and _latin_text(v):  # charset.store_minimum speaks for this one
            continue
        missing = cps - have
        if missing and len(missing) <= NEARLY * len(cps):
            near[name] = missing
    if near:
        lacking = defaultdict(list)
        for name, missing in near.items():
            for cp in missing:
                lacking[cp].append(name)
        # texts come in code pages; the Adobe and Google sets are plans for a character set, so a gap there is only a hint
        encodings = [name for name in near if db["meta"][name]["group"] in ("Windows", "ISO / ASCII", "East Asian")]
        east = any(db["meta"][name].get("optional") for name in near)
        listed = ", ".join(f"{name} {len(missing)}" for name, missing in sorted(near.items(), key=lambda kv: len(kv[1]))[:6])
        yield Hit(key="sets short of a few characters", measured=f"missing: {listed}" + (" …" if len(near) > 6 else ""),
                  expected="none missing", severity="medium" if east else None, action=None if encodings else "ok",
                  glyphs=[f"{cp_label(cp)}: {', '.join(names[:3])}{' …' if len(names) > 3 else ''}"
                          for cp, names in sorted(lacking.items(), key=lambda kv: (-len(kv[1]), kv[0]))],
                  summary=f"{len(near)} character set{'s' if len(near) != 1 else ''} lack{'s' if len(near) == 1 else ''} only a few characters: {listed}")


def _by_block(cps):
    """'Latin Extended-A 3, Latin-1 Supplement 1': the missing characters by Unicode block, largest first."""
    from collections import Counter as C
    from fontTools import unicodedata as ucd
    counts = C(ucd.block(chr(cp)) for cp in cps)
    return ", ".join(f"{b} {n}" for b, n in counts.most_common(6))


@check(id="charset.required", category="C", scope="package", requires=("charsets",),
       title="The project's own character sets are complete",
       classification="Character set / Required sets / Missing characters",
       what="every character of each character set the project requires is in the font",
       basis="A character set the studio or a client asked for is part of the specification of the font.",
       fix="Draw the missing characters (the report lists them; Glyphs: Add Glyphs takes the glyph names it gives).", severity="medium")
def required(views, ctx=None):
    own = (ctx or {}).get("charsets") or {}
    for name, cps in own.items():
        groups = {}
        for v in views:
            if v.ok and v.is_sfnt:
                gone = tuple(sorted(cps - set(v.cmap)))
                if gone:
                    groups.setdefault(gone, []).append(v)
        for gone, vs in sorted(groups.items(), key=lambda kv: kv[1][0].rel):
            shown = [cp_label(cp) for cp in gone[:200]]
            yield Hit(key=f"{name}: {len(gone)} of {len(cps)} missing", measured=f"{len(gone)} of {len(cps)} characters missing",
                      expected="every character of the set", glyphs=shown, files=[v.rel for v in vs],
                      summary=f"{len(gone)} character{'s' if len(gone) != 1 else ''} of “{name}” missing ({_by_block(gone)})")
