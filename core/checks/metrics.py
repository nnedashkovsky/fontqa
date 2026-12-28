"""Table values: OS/2, hhea, head, post (category F).

Values are compared with what the font itself implies (the weight word in the
style name, the bounding box, the cmap, the outlines of x and H) and with the
rest of the family. A font can be internally consistent and still differ from
its siblings, which is what breaks line spacing and style menus in a family.
"""

import math
import unicodedata
from collections import defaultdict

from fontTools.ttLib.tables.O_S_2f_2 import intersectUnicodeRanges

from . import Hit, NotAsked, check, files_of, installable, static
from ..figures import CANDIDATES, place
from ..fontview import glyph_label
from .names import WEIGHT_WORDS, WIDTH_WORDS, style_words

try:
    from fontTools.ttLib.tables.O_S_2f_2 import calcCodePageRanges
except ImportError:  # older fontTools
    calcCodePageRanges = None


def _style(v):
    return v.names.get("17") or v.names.get("2") or ""


def expected_weight(style):
    found = [WEIGHT_WORDS[w] for w in style_words(style) if w in WEIGHT_WORDS]
    return found[-1] if found else 400


def expected_width(style):
    found = [WIDTH_WORDS[w] for w in style_words(style) if w in WIDTH_WORDS]
    return found[-1] if found else 5


@check(id="os2.weight_class", category="F", scope="file", applies=lambda v: static(v) and installable(v),
       title="usWeightClass matches the style name",
       classification="Table values / OS/2 / usWeightClass",
       what="usWeightClass equals the class of the weight word in the style name (Light 300, Bold 700 …; none → 400)",
       basis="OpenType spec, OS/2.usWeightClass; Windows sorts and links styles by it.",
       fix="Set the weight class per style in the source (instance settings).", severity="medium")
def weight_class(v):
    style = _style(v)
    exp, got = expected_weight(style), v.style.get("weight_class")
    if got == exp or (got == 250 and exp in (100, 200)):  # 250: the old remedy against Windows emboldening the thinnest styles
        return
    slight = exp == 400 or abs(got - exp) < 150  # one step off keeps the order of the styles; more puts a style in another's place
    yield Hit(key="weight class ≠ style name", measured=f"{got} for {style!r}", expected=str(exp),
              summary=f"usWeightClass {got}, style {style!r} implies {exp}",
              action="confirm" if slight else None, severity="low" if slight else None)


@check(id="os2.width_class", category="F", scope="file", applies=lambda v: static(v) and installable(v),
       title="usWidthClass matches the style name",
       classification="Table values / OS/2 / usWidthClass",
       what="usWidthClass is 5 unless the style name has a width word (Condensed, Expanded …)",
       basis="OpenType spec, OS/2.usWidthClass; Windows shows width words such as 'Semi-Expanded' "
             "next to styles that are not wider.",
       fix="Set usWidthClass to 5 for styles that are not width variants.", severity="medium", action="confirm",
       symptoms=("Windows font dialog: styles show width descriptors (Semi-Expanded, Expanded…)",))
def width_class(v):
    style = _style(v)
    exp, got = expected_width(style), v.style.get("width_class")
    if got != exp:
        yield Hit(key="width class ≠ style name", measured=f"{got} for {style!r}", expected=str(exp),
                  summary=f"usWidthClass {got}, style {style!r} implies {exp}")


@check(id="metrics.family_vertical", category="F", scope="family",
       title="Vertical metrics are the same across the family",
       classification="Table values / Vertical metrics / Family consistency",
       what="UPM, hhea, OS/2 typo and win metrics, USE_TYPO_METRICS and underline are the same for every style",
       basis="Different line metrics make lines jump when styles are mixed in one paragraph.",
       fix="Use one set of vertical metrics for the whole family (custom parameters at font level).",
       severity="medium", symptoms=("All applications: line spacing changes when a word is set in another style",))
def family_vertical(group):
    """What counts is the line each system builds from the values; a stored number no system reads is only noted."""
    if len(group) < 2:
        raise NotAsked
    moved = False
    for system, get in (("macOS", _mac_line), ("Windows", _windows_line)):
        lines = {v.rel: get(v) for v in group}
        counts = defaultdict(int)
        for line in lines.values():
            counts[line] += 1
        common = max(counts, key=counts.get)
        odd = [v for v in group if max(abs(a - b) for a, b in zip(lines[v.rel], common)) > 0.005]
        if odd:
            moved = True
            shown = lambda line: f"{line[0]:.3f} up, {line[1]:.3f} high"
            yield Hit(key=f"line metrics differ on {system}", files=files_of(odd),
                      measured="; ".join(f"{shown(k)} × {n}" for k, n in sorted(counts.items(), key=lambda kv: -kv[1])[:6]) + " (in em)",
                      expected=f"{shown(common)} everywhere",
                      summary=f"the line is not the same in every style on {system}")
    fields = {
        "UPM": lambda v: v.facts["metrics"]["upm"],
        "hhea": lambda v: tuple(v.facts["metrics"]["hhea"]),
        "typo": lambda v: tuple(v.facts["metrics"].get("typo") or ()),
        "win": lambda v: tuple(v.facts["metrics"].get("win") or ()),
        "USE_TYPO_METRICS": lambda v: "USE_TYPO_METRICS" in (v.style.get("fs_selection") or []),
        "underline": lambda v: tuple(v.facts["metrics"]["underline"]),
    }
    differ = {label: {get(v) for v in group} for label, get in fields.items() if len({get(v) for v in group}) > 1}
    if moved:  # the values behind the finding above; the underline is a question of its own
        differ = {k: vs for k, vs in differ.items() if k == "underline"}
    if differ:
        yield Hit(key="stored values differ without moving the line", files=files_of(group),
                  measured="; ".join(f"{k}: {', '.join(str(x) for x in sorted(vs, key=str)[:4])}" for k, vs in differ.items()),
                  expected="one value for the family", action="ok", severity="low",
                  summary=f"Not the same in every style, though the line does not move: {', '.join(differ)}")


def _mac_line(v):
    """(ascent, line height) in em, as macOS builds the line: from hhea."""
    m = v.facts["metrics"]
    asc, desc, gap = m["hhea"]
    return round(asc / m["upm"], 4), round((asc - desc + gap) / m["upm"], 4)


def _windows_line(v):
    """The same for Windows: typo metrics when USE_TYPO_METRICS is set, win metrics otherwise."""
    m = v.facts["metrics"]
    if m.get("typo") and "USE_TYPO_METRICS" in (v.style.get("fs_selection") or []):
        asc, desc, gap = m["typo"]
    elif m.get("win"):
        asc, desc, gap = m["win"][0], -m["win"][1], 0
    else:
        return _mac_line(v)
    return round(asc / m["upm"], 4), round((asc - desc + gap) / m["upm"], 4)


@check(id="metrics.win_clipping", category="F", scope="file",
       title="Nothing is clipped on Windows",
       classification="Table values / Vertical metrics / Clipping",
       what="no letter is drawn above usWinAscent or below usWinDescent",
       basis="Programs that draw text with Windows GDI cut off anything outside usWinAscent/usWinDescent.",
       fix="Raise usWinAscent/usWinDescent to the tallest and the lowest letter; with USE_TYPO_METRICS on, that does not change "
           "the line spacing.", severity="medium",
       symptoms=("Windows, older applications: tops of accented capitals or bottoms of descenders are cut off",))
def win_clipping(v):
    m = v.facts["metrics"]
    if not m.get("win"):
        return
    asc, desc = m["win"]
    ymin, ymax = m["bbox"][1], m["bbox"][3]
    if asc >= ymax and desc >= -ymin:
        return
    everyday, cut, worst = _everyday_letters(), [], 0
    for cp, name in sorted(v.cmap.items()):
        if unicodedata.category(chr(cp))[0] != "L":
            continue
        low, high = _vertical_extent(v, name, asc, desc)
        over = max(high - asc, -desc - low)
        if over > 0:
            cut.append((over, cp, name))
            if cp in everyday:
                worst = max(worst, over)
    expected = f"win ≥ {ymax}/{-ymin}"
    if not cut:
        yield Hit(key="only symbols exceed win metrics", measured=f"win {asc}/{desc}, bbox {ymin}…{ymax}", expected=expected,
                  action="ok", severity="low", summary=f"only symbols or unencoded glyphs reach past the win metrics ({-desc}…{asc})")
        return
    cut.sort(reverse=True)
    serious = worst > 0.02 * m["upm"]
    yield Hit(key="letters exceed win metrics", measured=f"win {asc}/{desc}; {len(cut)} letters reach past it, by up to {round(cut[0][0])}",
              expected=expected, glyphs=[f"{glyph_label(v, name)} by {round(over)}" for over, cp, name in cut], names=[name for _, _, name in cut],
              # the letters everyone types first: they decide how serious it is
              places=[place(name, *_win_lines(v, name, asc, desc), note=f"cut by {round(over)}")
                      for over, cp, name in sorted(cut, key=lambda c: (c[1] not in everyday, -c[0], c[1]))[:CANDIDATES]],
              action=None if serious else "confirm", severity=None if serious else "low",
              summary=f"{len(cut)} letter{'s' if len(cut) != 1 else ''} reach past the win metrics" + ("" if serious else ", common ones by a hair at most"))


def _win_lines(v, name, asc, desc):
    low, high = _vertical_extent(v, name, asc, desc)
    if high > asc:
        yield {"y": asc, "name": f"usWinAscent {asc}", "cut": 1}
    if low < -desc:
        yield {"y": -desc, "name": f"usWinDescent {desc}", "cut": -1}


def _everyday_letters():
    """Letters of the European Windows code pages: a cut Ö is seen by everyone, a cut Ǻ by almost nobody."""
    from .charset import charsets
    return frozenset().union(*(cps for name, cps in charsets().items() if any(f"(cp125{n})" in name for n in (0, 1, 2, 3, 4, 7))))


def _vertical_extent(v, name, asc, desc):
    if v.facts.get("outline") == "glyf":  # inside by the glyph header: no need to draw thousands of ideographs
        g = v.font["glyf"][name]
        low, high = (getattr(g, "yMin", 0) or 0, getattr(g, "yMax", 0) or 0) if g.numberOfContours else (0, 0)
        if high <= asc and low >= -desc:
            return low, high
        # the header counts curve handles too: a letter without a node at its top looks taller than it is drawn
    b = v.bounds(name)
    return (b[1], b[3]) if b else (0, 0)


@check(id="metrics.line_spacing", category="F", scope="file",
       title="Line spacing agrees between macOS and Windows",
       classification="Table values / Vertical metrics / Platform line spacing",
       what="hhea line height equals the Windows one (typo with USE_TYPO_METRICS, else win)",
       basis="macOS uses hhea, Windows uses win or typo metrics; a mismatch gives different leading per platform.",
       fix="Make hhea ascender − descender + lineGap equal to the metric Windows uses.", severity="low",
       action="confirm")
def line_spacing(v):
    m = v.facts["metrics"]
    if not m.get("typo"):
        return
    hhea = m["hhea"][0] - m["hhea"][1] + m["hhea"][2]
    use_typo = "USE_TYPO_METRICS" in (v.style.get("fs_selection") or [])
    win = m["typo"][0] - m["typo"][1] + m["typo"][2] if use_typo else m["win"][0] + m["win"][1]
    if abs(hhea - win) > m["upm"] * 0.01:
        yield Hit(key="hhea ≠ Windows line height", measured=f"hhea {hhea}, {'typo' if use_typo else 'win'} {win}",
                  expected="equal", summary=f"line height {hhea} on macOS vs {win} on Windows")


@check(id="metrics.use_typo", category="F", scope="file",
       title="USE_TYPO_METRICS is set",
       classification="Table values / OS/2 / USE_TYPO_METRICS",
       what="fsSelection bit 7 is set", basis="OpenType spec recommends the bit for new fonts; "
       "without it Windows uses win metrics, which also guard clipping and often give loose leading.",
       fix="Turn on 'Use Typo Metrics' in the source and keep typo metrics as the intended line spacing.",
       severity="low", action="confirm")
def use_typo(v):
    m = v.facts["metrics"]
    if "USE_TYPO_METRICS" in (v.style.get("fs_selection") or []) or not (m.get("typo") and m.get("win")):
        return
    mac, windows = _mac_line(v)[1], _windows_line(v)[1]
    typo = (m["typo"][0] - m["typo"][1] + m["typo"][2]) / m["upm"]
    if abs(mac - windows) <= 0.01:
        yield Hit(key="USE_TYPO_METRICS off, spacing agrees", measured=f"off; line {mac:.3f} em on macOS, {windows:.3f} on Windows",
                  expected="on, or equal line spacing", action="ok", summary="USE_TYPO_METRICS is off, the line spacing agrees without it")
    else:
        cure = abs(mac - typo) <= 0.01
        yield Hit(key="USE_TYPO_METRICS off", measured=f"off; line {mac:.3f} em on macOS, {windows:.3f} on Windows, typo metrics give {typo:.3f}",
                  expected="on", summary="USE_TYPO_METRICS is off" + ("; turning it on gives Windows the line spacing of macOS" if cure else ""))


@check(id="metrics.x_cap_height", category="F", scope="file", applies=lambda v: v.is_sfnt or v.fmt.startswith("WOFF"),
       title="Stated x-height and cap height match the drawing",
       classification="Table values / OS/2 / sxHeight, sCapHeight",
       what="sxHeight equals the top of x, sCapHeight the top of H (within 0.5% of UPM)",
       basis="OpenType spec, OS/2 version 2+; apps use them for small caps, superscripts and fallback sizing.",
       fix="Set x-height and cap height in the source masters to the drawn heights.", severity="low",
       action="confirm")
def x_cap_height(v):
    m = v.facts["metrics"]
    where = "Font info" if v.is_source else "OS/2"
    tol = m["upm"] * 0.005
    for label, cp, field in (("x-height", 0x78, "x_height"), ("cap height", 0x48, "cap_height")):
        stated = m.get(field)
        name = v.cmap.get(cp)
        if stated is None or name is None:
            continue
        b = v.bounds(name)
        if b and abs(b[3] - stated) > tol:
            yield Hit(places=[place(name, {"y": stated, "name": f"{label} in {where}: {stated}"}, note=f"drawn {round(b[3])}")], names=[name],
                      key=f"{label} ≠ drawn", measured=f"{where} {stated}, drawn {round(b[3])}", expected=str(round(b[3])),
                      summary=f"{where} {label} {stated}, glyph {chr(cp)} reaches {round(b[3])}")


SCRIPT_BITS = {0: ("Latn", "Latin"), 7: ("Grek", "Greek"), 9: ("Cyrl", "Cyrillic"), 10: ("Armn", "Armenian"), 11: ("Hebr", "Hebrew"), 13: ("Arab", "Arabic"),
               15: ("Deva", "Devanagari"), 16: ("Beng", "Bengali"), 24: ("Thai", "Thai"), 26: ("Geor", "Georgian"), 49: ("Hira", "Hiragana"),
               50: ("Kana", "Katakana"), 56: ("Hang", "Hangul"), 59: ("Hani", "Han")}


@check(id="os2.unicode_ranges", category="F", scope="file",
       title="Unicode range bits match the character set",
       classification="Table values / OS/2 / ulUnicodeRange",
       what="ulUnicodeRange bits equal the ones fontTools derives from the cmap",
       basis="OpenType spec, OS/2.ulUnicodeRange; Windows and Office use the bits for font fallback. "
             "Some clients ask for bits off on purpose.",
       fix="Let the export compute the bits, or record why they differ.", severity="low", action="ok")
def unicode_ranges(v):
    want = set(intersectUnicodeRanges(set(v.cmap)))
    have = set(v.facts["metrics"].get("unicode_ranges") or [])
    missing, extra = sorted(want - have), sorted(have - want)
    if missing or extra:
        parts = ([f"off but used: {missing}"] if missing else []) + ([f"on but unused: {extra}"] if extra else [])
        counts = v.facts["glyphs"]["scripts"]
        hidden = [name for bit, (code, name) in SCRIPT_BITS.items() if bit in missing and counts.get(code, 0) >= 30]
        yield Hit(key="a script of the font is not declared" if hidden else "range bits differ from cmap", measured="; ".join(parts), expected=f"bits {sorted(want)}",
                  action="confirm" if hidden else None,
                  summary=(f"{', '.join(hidden)} is in the font but not declared: " if hidden else "") + "ulUnicodeRange " + "; ".join(parts))


@check(id="os2.codepage_ranges", category="F", scope="file",
       title="Code page bits match the character set",
       classification="Table values / OS/2 / ulCodePageRange",
       what="ulCodePageRange bits equal the ones fontTools derives from the cmap",
       basis="OpenType spec, OS/2.ulCodePageRange; Windows uses them to decide which scripts a font supports.",
       fix="Let the export compute the bits.", severity="low", action="ok",
       applies=lambda v: calcCodePageRanges is not None)
def codepage_ranges(v):
    want = set(calcCodePageRanges(set(v.cmap)))
    have = set(v.facts["metrics"].get("codepage_ranges") or [])
    missing, extra = sorted(want - have), sorted(have - want)
    if missing or extra:
        parts = ([f"off but supported: {missing}"] if missing else []) + ([f"on but not supported: {extra}"] if extra else [])
        # bits 0–8 and 16–21 are the languages Windows asks a font about; the rest are Macintosh, OEM and DOS pages
        asked = [b for b in missing if b <= 8 or 16 <= b <= 21]
        yield Hit(key="a supported language is not declared" if asked else "code page bits differ from cmap", action="confirm" if asked else None, measured="; ".join(parts), expected=f"bits {sorted(want)}",
                  summary="ulCodePageRange " + "; ".join(parts))


@check(id="post.italic", category="F", scope="file",
       title="Italic angle, caret and italic bit agree",
       classification="Table values / post, hhea / Italic angle and caret",
       what="italic fonts have a non-zero italicAngle, upright fonts zero; the caret slope follows the angle",
       basis="OpenType spec, post.italicAngle and hhea.caretSlopeRise/Run; apps slant the cursor and "
             "selection by them.",
       fix="Set the italic angle in the source masters; the export derives the caret from it.", severity="low")
def italic(v):
    angle = v.style.get("italic_angle") or 0
    rise, run, _ = v.facts["metrics"]["caret"]
    if v.italic and angle == 0:
        yield Hit(key="italic with angle 0", measured="italicAngle 0", expected="non-zero",
                  summary="italic font has italicAngle 0", action="confirm")
    if not v.italic and angle != 0 and "OBLIQUE" not in (v.style.get("fs_selection") or []):
        yield Hit(key="slanted but not marked italic", measured=f"italicAngle {angle}", expected="ITALIC bit or angle 0",
                  summary=f"italicAngle {angle} without the italic bit", severity="medium", action="confirm")
    if angle and rise:
        caret = math.degrees(math.atan2(run, rise))
        if abs(caret + angle) > 1:
            yield Hit(key="caret slope ≠ italic angle", measured=f"caret {caret:.1f}°, angle {angle}°",
                      expected=f"caret {-angle}°", summary=f"caret slope {caret:.1f}° vs italic angle {angle}°")
    if run and rise and not angle and not v.italic:
        yield Hit(key="the caret slopes in an upright font", measured=f"caret {math.degrees(math.atan2(run, rise)):.1f}°, italicAngle 0", expected="caret 0°",
                  summary=f"the caret slopes by {math.degrees(math.atan2(run, rise)):.1f}° in an upright font")


def has_os2(v):
    return not v.is_source and "OS/2" in (v.facts.get("tables") or ())


@check(id="os2.decoration", category="F", scope="file", applies=has_os2,
       confirm=lambda vs: f"underline, strikeout, superscript and subscript have sizes in {len(vs)} files",
       title="Underline, strikeout and superscript have a size",
       classification="Table values / OS/2, post / Underline, strikeout, superscript",
       what="the thickness of the underline and the strikeout and the size of superscript and subscript are not zero",
       basis="Applications draw these lines and shrink these letters by the numbers in post and OS/2. A zero means no line at all, or letters "
             "without a size; some programs fall back to a guess, others draw nothing.",
       fix="Set the values in the source, or remove the custom parameter so that the export fills them in.", severity="medium", action="confirm",
       symptoms=("Word, browsers: underlined or struck text shows no line, or a hairline",))
def decoration(v):
    o, zero = v.font["OS/2"], []
    if v.facts["metrics"]["underline"][1] <= 0:
        zero.append("underline thickness")
    if o.yStrikeoutSize <= 0:
        zero.append("strikeout thickness")
    if min(o.ySuperscriptXSize, o.ySuperscriptYSize) <= 0:
        zero.append("superscript size")
    if min(o.ySubscriptXSize, o.ySubscriptYSize) <= 0:
        zero.append("subscript size")
    if zero:
        yield Hit(key="a size of zero", measured=", ".join(f"{z} 0" for z in zero), expected="a size", summary=f"{', '.join(zero)}: zero")


def _one_width(v):
    """(share of the letters and figures that have the most common width, how many there are, that width)."""
    from collections import Counter
    widths = [v.widths[g] for cp, g in v.cmap.items() if cp < 0x2000 and unicodedata.category(chr(cp))[0] in "LN" and v.widths.get(g)]
    if not widths:
        return 0, 0, 0
    width, n = Counter(widths).most_common(1)[0]
    return n / len(widths), len(widths), width


@check(id="post.fixed_pitch", category="F", scope="file", applies=has_os2,
       title="The monospaced flag tells the truth",
       classification="Table values / post, OS/2 / isFixedPitch, PANOSE",
       what="isFixedPitch and the PANOSE proportion say “monospaced” when the letters have one width, and only then",
       basis="Editors and terminals list only fonts marked as monospaced; a proportional font marked so is set in cells of one width, "
             "in Windows consoles and in some PDF viewers.",
       fix="Set isFixedPitch (Glyphs: the isFixedPitch parameter) and the fourth PANOSE number (9 for monospaced) to match the widths.", severity="medium", action="confirm",
       symptoms=("Code editors, terminals: the font is missing from the list, or letters stand far apart",))
def fixed_pitch(v):
    share, count, width = _one_width(v)
    if count < 20:
        return
    mono, said = share >= 0.95, bool(v.style.get("fixed_pitch"))
    if share >= 0.8 and not mono:  # a handful of odd widths: neither answer would be a mistake
        return
    if said != mono:
        yield Hit(key="isFixedPitch is on in a proportional font" if said else "isFixedPitch is off in a monospaced font",
                  measured=f"isFixedPitch {int(said)}, {'one width' if mono else 'many widths'}", expected=f"isFixedPitch {int(mono)}",
                  summary="marked as monospaced, but the letters have many widths" if said else f"the letters have one width ({width}), but the font is not marked as monospaced")
    panose = v.facts["metrics"].get("panose") or [0] * 10
    if panose[0] == 2 and (panose[3] == 9) != mono and not (mono and not panose[3]):  # 0 means “any”: nothing is claimed
        yield Hit(key="PANOSE proportion against the widths", measured=f"PANOSE proportion {panose[3]}, {'one width' if mono else 'many widths'}",
                  expected="9 (monospaced)" if mono else "anything but 9", severity=None if panose[3] == 9 else "low",
                  summary=f"PANOSE says {'monospaced' if panose[3] == 9 else 'proportional'}, the widths say the opposite")


OLD_AVERAGE = dict(zip("abcdefghijklmnopqrstuvwxyz ", (64, 14, 27, 35, 100, 20, 14, 42, 63, 3, 6, 35, 20, 56, 56, 17, 4, 49, 56, 71, 31, 10, 18, 3, 18, 2, 166)))


@check(id="os2.average_width", category="F", scope="file", applies=has_os2,
       title="The average width is that of the glyphs",
       classification="Table values / OS/2 / xAvgCharWidth",
       what="xAvgCharWidth is within 40 % of the average the glyphs give",
       basis="OpenType spec, OS/2.xAvgCharWidth: the average of all non-zero widths (up to version 2: a weighted average of a–z and space). Windows "
             "programs take it for column widths, tabs and form fields.",
       fix="Let the export calculate it: remove the custom value.", severity="low", action="confirm")
def average_width(v):
    stated = v.font["OS/2"].xAvgCharWidth
    widths = [w for w in v.widths.values() if w > 0]
    if not widths:
        return
    counted = [sum(widths) / len(widths)]
    letters = [v.widths.get(v.cmap.get(ord(c))) for c in OLD_AVERAGE]
    if all(letters):
        counted.append(sum(w * k for w, k in zip(letters, OLD_AVERAGE.values())) / 1000)
    if min(abs(stated - c) / c for c in counted) > 0.4:
        yield Hit(key="average width far off", measured=f"{stated}, the glyphs give {counted[0]:.0f}", expected=f"about {counted[0]:.0f}",
                  summary=f"xAvgCharWidth is {stated}, the glyphs give {counted[0]:.0f}")


@check(id="post.format", category="F", scope="file", applies=lambda v: v.lineage == "Web" and v.facts.get("outline") == "glyf",
       title="Web fonts without glyph names",
       classification="Table values / post / Format",
       what="TrueType web fonts use post format 3 (no glyph names)",
       basis="Glyph names in post 2.0 only add bytes to a web font; browsers never read them "
             "(usually harmless).",
       fix="Drop glyph names from the web build (post format 3).", severity="low", action="ok")
def post_format(v):
    fmt = v.facts["metrics"].get("post_format")
    if fmt == 2:
        yield Hit(key="post format 2 in web fonts", measured="post 2.0 with glyph names", expected="post 3.0",
                  summary="web font keeps glyph names (post 2.0)")


@check(id="tables.hinting", category="F", scope="file", applies=lambda v: v.facts.get("outline") == "glyf",
       title="TrueType hinting tables are present",
       classification="Table values / Hinting / fpgm, prep, cvt",
       what="TrueType fonts carry hinting tables, or at least a prep program that turns on dropout control",
       basis="Without hinting, Windows GDI renders small sizes unevenly; without dropout control thin "
             "strokes can vanish at low resolutions (usually harmless for display use).",
       fix="Autohint (ttfautohint) or add a minimal prep with dropout control at export.", severity="low", action="ok")
def hinting(v):
    tables = set(v.facts.get("tables", []))
    missing = [t for t in ("fpgm", "prep", "cvt ") if t not in tables]
    if missing:
        yield Hit(key="no hinting tables", measured="missing " + ", ".join(t.strip() for t in missing),
                  expected="fpgm, prep, cvt", summary="Unhinted: no " + ", ".join(t.strip() for t in missing))
