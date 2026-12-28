"""OpenType layout (category D).

The checks read GSUB/GPOS structurally rather than shaping text: which scripts
are registered, which glyphs no feature can reach, which kerning pairs are
hidden behind an earlier subtable. The last one is RT's P-04: a class-based
PairPos subtable (format 2) "matches" every first glyph in its coverage, even
with a zero value, so a later subtable never sees those first glyphs. Measured on
2026-12-27 with one font: Chromium 159, HarfBuzz 11.0.1 and CoreText (macOS) all
stop there; HarfBuzz 8.3 went on when the second glyph had no class, so an old
HarfBuzz is no witness that such a pair works.
"""

import re
import unicodedata
from collections import Counter, defaultdict

from . import Hit, check, sfnt
from ..figures import CANDIDATES, place, row
from ..fontview import glyph_label

SCRIPT_TAGS = {"Latn": "latn", "Cyrl": "cyrl", "Grek": "grek", "Arab": "arab", "Hebr": "hebr",
               "Armn": "armn", "Geor": "geor", "Thai": "thai", "Hani": "hani", "Kana": "kana",
               "Hira": "kana", "Hang": "hang", "Deva": "dev2", "Beng": "bng2"}
SUFFIXES = {"sc": "smcp or c2sc", "smcp": "smcp", "c2sc": "c2sc", "case": "case", "tf": "tnum", "tab": "tnum", "tnum": "tnum", "pnum": "pnum",
            "osf": "onum", "onum": "onum", "lf": "lnum", "lnum": "lnum", "sups": "sups", "sinf": "sinf", "subs": "subs", "numr": "numr and frac",
            "dnom": "dnom and frac", "salt": "salt", "alt": "salt", "swsh": "swsh", "locl": "locl", "liga": "liga", "dlig": "dlig",
            "init": "init", "fina": "fina", "medi": "medi", "zero": "zero", "ordn": "ordn", "titl": "titl"}
NOT_IN_AALT = {"aalt", "locl", "ccmp", "rvrn", "init", "medi", "fina", "isol", "rlig", "calt", "clig",
               "liga", "dlig", "frac", "numr", "dnom", "rclt", "ljmo", "vjmo", "tjmo"}
IGNORED_GLYPHS = {".notdef", ".null", "NULL", "nonmarkingreturn", "CR", "uni000D", "uni0000"}


def _lookups(table):
    """Lookups with Extension (GSUB 7 / GPOS 9) unwrapped: list of (type, [subtables])."""
    out = []
    if not table.LookupList:
        return out
    for lk in table.LookupList.Lookup:
        subs, ltype = [], lk.LookupType
        for st in lk.SubTable:
            if ltype in (7, 9) and hasattr(st, "ExtSubTable"):
                subs.append(st.ExtSubTable)
                ltype_real = st.ExtensionLookupType
            else:
                subs.append(st)
                ltype_real = ltype
        out.append((ltype_real if subs else ltype, subs))
    return out


def _feature_lookups(table, tag=None, exclude=()):
    idx = set()
    if table.FeatureList:
        for fr in table.FeatureList.FeatureRecord:
            if (tag is None or fr.FeatureTag == tag) and fr.FeatureTag not in exclude:
                idx.update(fr.Feature.LookupListIndex)
    return idx


def feature_single_map(font, tag):
    """glyph -> first output of single/alternate substitutions in feature `tag`."""
    out = {}
    if "GSUB" not in font:
        return out
    table = font["GSUB"].table
    lookups = _lookups(table)
    for i in sorted(_feature_lookups(table, tag)):
        ltype, subs = lookups[i]
        for st in subs:
            if ltype == 1:
                for g, o in st.mapping.items():
                    out.setdefault(g, o)
            elif ltype == 3:
                for g, alts in st.alternates.items():
                    if alts:
                        out.setdefault(g, alts[0])
    return out


@check(id="layout.scripts", category="D", scope="file", applies=sfnt,
       title="Scripts of the character set are registered",
       classification="OpenType layout / Script list / Missing scripts",
       what="every script with at least 10 letters in the cmap gets the font's features: through its own script record, or through DFLT",
       basis="Shaping engines pick features by script; a script without a record uses DFLT, and what DFLT does not list is lost.",
       fix="Let the export register the scripts (languagesystem statements), or give DFLT the same features.",
       severity="medium", action="confirm")
def scripts(v):
    lost, through_default = {}, []
    counts = v.facts["glyphs"]["scripts"]
    for tag in ("GSUB", "GPOS"):
        if not (v.facts.get("layout") or {}).get(tag):
            continue
        features = _features_by_script(v.font[tag].table)
        # what a script may be missing: features the others have, leaving out aalt (a list) and those bound to one script
        common = set().union(*features.values()) - {"aalt"} - SCRIPT_BOUND if features else set()
        for code, n in sorted(counts.items()) if common else ():  # nothing but aalt: there is nothing to lose
            ot = SCRIPT_TAGS.get(code)
            if not ot or n < 10 or ot in features:
                continue
            gone = common - features.get("DFLT", set())
            if gone:
                lost.setdefault(ot, set()).update(gone)
            elif ot not in through_default:
                through_default.append(ot)
    if lost:
        shown = "; ".join(f"{ot}: {', '.join(sorted(fs)[:8])}{' …' if len(fs) > 8 else ''}" for ot, fs in sorted(lost.items()))
        yield Hit(key="scripts without their features", measured=f"no script record, and DFLT does not give {shown}", expected="the same features for every script",
                  summary=f"{', '.join(sorted(lost))} text may lose features the font has ({', '.join(sorted(set().union(*lost.values()))[:4])})")
    only = [ot for ot in through_default if ot not in lost]
    if only:
        yield Hit(key="scripts served by DFLT", measured=f"no record for {', '.join(only)}; DFLT has the same features", expected="a script record each",
                  action="ok", severity="low", summary=f"{', '.join(only)} not registered, DFLT gives them the same features")


SCRIPT_BOUND = {"locl", "init", "medi", "fina", "isol", "med2", "fin2", "fin3", "rlig", "ljmo", "vjmo", "tjmo", "akhn", "rphf", "half", "blwf",
                "pstf", "abvs", "blws", "psts", "haln", "nukt", "pres", "vatu", "cjct", "rkrf"}


def _features_by_script(table):
    """script tag -> features of its default language system."""
    out = {}
    if table.ScriptList and table.FeatureList:
        records = table.FeatureList.FeatureRecord
        for rec in table.ScriptList.ScriptRecord:
            system = rec.Script.DefaultLangSys or (rec.Script.LangSysRecord[0].LangSys if rec.Script.LangSysRecord else None)
            out[rec.ScriptTag.strip()] = {records[i].FeatureTag for i in system.FeatureIndex} if system else set()
    return out


@check(id="layout.unreachable", category="D", scope="outline", applies=sfnt,
       title="Every glyph can be reached",
       classification="OpenType layout / Glyph access / Unreachable glyphs",
       what="every glyph can be reached from the cmap through some feature (including aalt) or as a component",
       basis="A glyph no feature produces cannot be typed. When its name ends in a feature suffix (.ss01, .sc, .tf), the feature was "
             "forgotten; other leftovers only add bytes.",
       fix="Add the glyph to its feature (the suffix suggests which) or remove it from the export.",
       severity="medium", symptoms=("All applications: alternates drawn for the font cannot be used",))
def unreachable(v):
    from fontTools import subset
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.notdef_outline = True
    opts.glyph_names = True
    s = subset.Subsetter(opts)
    s.populate(unicodes=list(v.cmap))
    font = v.font
    s._closure_glyphs(font)
    reached = set(s.glyphs_retained)
    left = [g for g in v.glyph_order if g not in reached and g not in IGNORED_GLYPHS]
    if not left:
        return
    working = {_suffix(g) for g in reached} - {None}
    count = Counter(_suffix(g) for g in left)
    forgotten, partial, spare = [], [], []
    names = lambda found: [g.split(" → ")[0] for g in found]
    shown = lambda found: {"names": names(found), "places": [place(g) for g in names(found)[:CANDIDATES]]}
    for g in left:
        suffix = _suffix(g)
        if suffix is None:
            spare.append(g)
        else:  # .alt promises no particular feature, and one stray glyph is a leftover rather than a forgotten feature
            (partial if suffix in working or suffix == "alt" or count[suffix] < 2 else forgotten).append(f"{g} → {_feature_of(suffix)}?")
    if forgotten:
        yield Hit(key="a feature is missing", measured=f"{len(forgotten)} glyphs", expected="0", glyphs=forgotten, **shown(forgotten),
                  summary=f"{len(forgotten)} alternate{'s' if len(forgotten) != 1 else ''} cannot be typed: no feature uses their suffix")
    if partial:
        yield Hit(key="glyphs left out of their feature", measured=f"{len(partial)} glyphs", expected="0", glyphs=partial, action="confirm", **shown(partial),
                  severity="low", summary=f"{len(partial)} alternate{'s' if len(partial) != 1 else ''} cannot be typed: left out of the feature, or left over")
    if spare:
        yield Hit(key="glyphs nothing uses", measured=f"{len(spare)} glyphs", expected="0", glyphs=spare, action="ok", severity="low", **shown(spare),
                  summary=f"{len(spare)} glyph{'s' if len(spare) != 1 else ''} that no character, feature or component uses")


def _suffix(name):
    """The part of a glyph name that names a feature: 'a.ss01' -> 'ss01', 'one.tf.alt' -> 'tf', 'f_f.old' -> None."""
    for part in name.split(".")[1:]:
        if part in SUFFIXES or re.fullmatch(r"(ss|cv)\d\d", part):
            return part
    return None


def _feature_of(suffix):
    return SUFFIXES.get(suffix, suffix)


DIGITS = [chr(c) for c in range(0x30, 0x3A)]
FIGURES = {"tnum": "tabular figures", "lnum": "lining figures", "onum": "old-style figures", "pnum": "proportional figures", "sups": "superscripts", "subs": "subscripts",
           "sinf": "scientific inferiors", "numr": "numerators", "dnom": "denominators"}
SMALL_CAPS = {"smcp": ("abcdefghijklmnopqrstuvwxyz", "абвгдежзийклмнопрстуфхцчшщъыьэюя"), "c2sc": ("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ")}


@check(id="layout.alternates", category="D", scope="file", applies=lambda v: sfnt(v) and bool((v.facts.get("layout") or {}).get("GSUB")),
       title="Figures and small caps are complete in their features",
       classification="OpenType layout / GSUB / Gaps and mix-ups in alternates",
       what="a feature for figures (tnum, onum, lnum, pnum, sups, subs, sinf, numr, dnom) has all ten of them or few; two figures never become one "
            "glyph; small caps do not leave out one to three letters of the alphabet; an alternate is named after the character it stands for",
       basis="A feature is typed as a list, by hand or by a script. One name left out or taken twice, and a phone number shows an 8 in place of a 3 or "
             "one figure of another size.",
       fix="Correct the list in the feature code: every figure and letter once, each with its own alternate.", severity="medium",
       symptoms=("All applications: with the feature on, one figure or letter stays as it was, or turns into another",))
def alternates(v):
    from fontTools import agl
    for tag, title in FIGURES.items():
        maps = feature_single_map(v.font, tag)
        digits = [v.cmap[ord(c)] for c in DIGITS if ord(c) in v.cmap]
        have = [d for d in digits if d in maps]
        if len(digits) < 10 or not have:
            continue
        lost = [d for d in digits if d not in maps]
        if len(have) >= 5 and lost and not (tag in ("tnum", "pnum") and _fits_already(v, tag, maps, have, lost)):
            yield Hit(key=f"{tag}: figures left out", measured=f"{len(have)} of 10", expected="all ten", names=lost, glyphs=[glyph_label(v, d) for d in lost],
                      places=[row([maps.get(d, d) for d in digits], odd=lost)], summary=f"{title} ({tag}) without {_said(v, lost)}")
        into = defaultdict(list)
        for d in have:
            into[maps[d]].append(d)
        twice = {g: ds for g, ds in into.items() if len(ds) > 1}
        if twice:
            yield Hit(key=f"{tag}: two figures become one", measured="; ".join(f"{_said(v, ds)} → {g}" for g, ds in twice.items()), expected="a glyph for each figure", severity="high",
                      names=[d for ds in twice.values() for d in ds], glyphs=[f"{glyph_label(v, d)} → {g}" for g, ds in twice.items() for d in ds],
                      places=[row([maps.get(d, d) for d in digits], odd=list(twice))],
                      summary=f"{title} ({tag}): " + "; ".join(f"{_said(v, ds, ' and ')} become the same glyph" for ds in twice.values()))
    for tag, alphabets in SMALL_CAPS.items():
        maps = feature_single_map(v.font, tag)
        for letters in alphabets if maps else ():
            here = [v.cmap[ord(c)] for c in letters if ord(c) in v.cmap]
            lost = [g for g in here if g not in maps]
            if 0 < len(lost) <= 3 and len(here) - len(lost) >= 20:
                yield Hit(key=f"{tag}: letters left out", measured=f"{len(here) - len(lost)} of {len(here)}", expected="the whole alphabet", names=lost,
                          glyphs=[glyph_label(v, g) for g in lost], places=[place(g, note=f"no {tag}") for g in lost], summary=f"small caps ({tag}) without {_said(v, lost)}")
    strange = []
    for tag in (*FIGURES, "smcp", "c2sc", "case", "zero"):
        for a, b in feature_single_map(v.font, tag).items():
            p, q = agl.toUnicode(a.split(".")[0]), agl.toUnicode(b.split(".")[0])
            if "." in b and len(p) == len(q) == 1 and p.upper() != q.upper() and unicodedata.category(p) == unicodedata.category(q):
                strange.append((tag, a, b))
    if strange:
        yield Hit(key="alternates of another character", measured=f"{len(strange)} substitutions", expected="an alternate of the same character", names=[b for _, _, b in strange],
                  severity="high", glyphs=[f"{tag}: {a} → {b}" for tag, a, b in strange], places=[row([a, b], odd=[b]) for _, a, b in strange[:CANDIDATES]],
                  summary="; ".join(f"{'in' if n else 'In'} {tag} {_said(v, [a])} turns into {b}" for n, (tag, a, b) in enumerate(strange[:3])) + (f" and {len(strange) - 3} more" if len(strange) > 3 else ""))


def _said(v, names, glue=", "):
    return glue.join(chr(cp) if (cp := v.char_of(n)) else n for n in names)


def _fits_already(v, tag, maps, have, lost):
    """Figures a width feature may leave alone: those that already have the width it gives the others (tnum), or any (pnum: a 0 is as wide either way)."""
    if tag == "pnum":
        return True
    return all(v.widths[d] == v.widths[maps[have[0]]] for d in lost)


@check(id="layout.ligatures", category="D", scope="file", applies=lambda v: sfnt(v) and bool((v.facts.get("layout") or {}).get("GSUB")),
       title="Every ligature can appear, and is the right one",
       classification="OpenType layout / GSUB ligatures / Rules that never apply",
       what="no ligature stands behind a shorter one that begins the same way, and a ligature whose name lists its letters stands for those letters",
       basis="Of the ligatures that begin with one glyph the first that fits is taken: with f f before f f i, the ffi is never seen. Exporters sort "
             "them by length; rules put together by other tools may not be sorted.",
       fix="Put the longer ligature first, or correct the letters it stands for.", severity="medium",
       symptoms=("All applications: ffi is set as ff + i, or fi turns into fl",))
def ligatures(v):
    dead, wrong = [], []
    for kind, subs in _lookups(v.font["GSUB"].table):
        if kind != 4:
            continue
        done = defaultdict(list)
        for st in subs:
            for first, rules in st.ligatures.items():
                for lig in rules:
                    rest = tuple(lig.Component)
                    before = next(((r, g) for r, g in done[first] if rest[:len(r)] == r), None)
                    if before and before != (rest, lig.LigGlyph):
                        dead.append((first, *rest, lig.LigGlyph, (first, *before[0])))
                    done[first].append((rest, lig.LigGlyph))
                    if not _same_letters((first, *rest), lig.LigGlyph):
                        wrong.append((first, *rest, lig.LigGlyph))
    if dead:
        yield Hit(key="ligatures that never apply", measured=f"{len(dead)} rules", expected="none", names=[d[-2] for d in dead],
                  glyphs=[f"{' + '.join(d[:-2])} → {d[-2]}: taken by {' + '.join(d[-1])}" for d in dead], places=[place(d[-2], note=f"never applies: {' + '.join(d[-1])} comes first") for d in dead[:CANDIDATES]],
                  summary=f"{len(dead)} ligature{'s' if len(dead) != 1 else ''} never appear{'s' if len(dead) == 1 else ''}: " + ", ".join(d[-2] for d in dead[:5]) + (f" and {len(dead) - 5} more" if len(dead) > 5 else ""))
    if wrong:
        yield Hit(key="ligatures of other letters", measured=f"{len(wrong)} rules", expected="the letters in its name", severity="high", names=[w[-1] for w in wrong],
                  glyphs=[f"{' + '.join(w[:-1])} → {w[-1]}" for w in wrong], places=[row(w, odd=[w[-1]]) for w in wrong[:CANDIDATES]],
                  summary="; ".join(f"{' + '.join(w[:-1])} gives {w[-1]}" for w in wrong[:3]) + (f" and {len(wrong) - 3} more" if len(wrong) > 3 else ""))


LATIN_LIGATURES = {"ff": "ff", "fi": "fi", "fl": "fl", "ffi": "ffi", "ffl": "ffl", "uniFB00": "ff", "uniFB01": "fi", "uniFB02": "fl", "uniFB03": "ffi", "uniFB04": "ffl"}


def _same_letters(parts, ligature):
    """Whether a ligature named after its letters (f_f_i, fi) is made of them. Names that tell nothing pass."""
    from fontTools import agl
    base = ligature.split(".")[0]
    named = list(LATIN_LIGATURES[base]) if base in LATIN_LIGATURES else base.split("_") if "_" in base.strip("_") else None
    if named is None:
        return True
    made = [p for part in parts for p in (list(LATIN_LIGATURES[part.split(".")[0]]) if part.split(".")[0] in LATIN_LIGATURES else part.split(".")[0].split("_"))]
    if len(named) != len(made):
        return True
    letter = lambda name: unicodedata.normalize("NFD", agl.toUnicode(name))[:1].upper()
    return all(not letter(a) or not letter(b) or letter(a) == letter(b) for a, b in zip(named, made))


@check(id="layout.kern_shadowed", category="D", scope="file", applies=sfnt,
       title="No kerning pairs hidden behind earlier subtables",
       classification="OpenType layout / GPOS kern / Unreachable pairs",
       what="no pair in a PairPos subtable has a first glyph that an earlier class-based subtable of the "
            "same lookup already covers and answers with another value",
       basis="A format-2 PairPos subtable applies to every first glyph in its coverage (with value 0 if "
             "the class pair is empty), so later subtables never see it.",
       fix="Move the hidden pairs into the first subtable that covers their first glyph, or split coverage "
           "so it does not overlap.", severity="medium",
       symptoms=("Chrome, macOS applications: these pairs are not kerned; a variable font spaces differently from its statics",))
def kern_shadowed(v):
    if "GPOS" not in v.font:
        return
    hidden, firsts = _hidden_pairs(v)
    if hidden:
        yield Hit(key="kerning pairs hidden by earlier subtables", measured=f"{hidden} pairs after {len(firsts)} first glyphs",
                  expected="0", glyphs=[glyph_label(v, g) for g in sorted(firsts)], names=sorted(firsts),
                  summary=f"{hidden} kerning pair{'s' if hidden != 1 else ''} never apply (first glyphs covered by an earlier subtable)")


def _value(record):
    """A pair value to compare: its numbers, and whether it varies along the axes."""
    if record is None:
        return (0, 0, 0, 0, False)
    return tuple(getattr(record, a, 0) or 0 for a in ("XPlacement", "YPlacement", "XAdvance", "YAdvance")) + (
        any(getattr(record, a, None) is not None for a in ("XPlaDevice", "YPlaDevice", "XAdvDevice", "YAdvDevice")),)


def _hidden_pairs(v, examples=None):
    """(number of pairs, first glyphs) that an earlier subtable answers with another value than the one written later.

    The first answer wins: a pair list (format 1) answers for the pairs it names, a class subtable (format 2) for every
    second glyph. A pair that gets the same value earlier is kerned as drawn: exporters put such pairs into the list at
    the start precisely because a class subtable would hide them. `examples`, a list, collects some of the pairs.
    """
    order = v.font.getGlyphOrder()
    hidden, firsts = 0, set()
    for ltype, subs in _lookups(v.font["GPOS"].table):
        if ltype != 2:
            continue
        listed = defaultdict(dict)  # first glyph -> {second glyph: value} of the pair lists so far
        rows = {}                   # first glyph -> (values, classes) of the first class subtable that covers it: it ends the search

        def compare(g, seconds, want):
            nonlocal hidden
            values, classes = rows[g]
            lost = [second for second in seconds if listed[g].get(second, values[classes.get(second, 0)]) != want]
            n = len(lost)
            hidden += n
            if examples is not None and len(examples) < 400:
                examples.extend((g, second) for second in lost[:12])
            if n:
                firsts.add(g)

        for st in subs:
            cov = st.Coverage.glyphs
            if st.Format == 1:
                for g, ps in zip(cov, st.PairSet):
                    for r in ps.PairValueRecord:
                        if g in rows:
                            if _nonzero(r.Value1) or _nonzero(getattr(r, "Value2", None)):
                                compare(g, (r.SecondGlyph,), _value(r.Value1))
                        else:
                            listed[g].setdefault(r.SecondGlyph, _value(r.Value1))
            elif st.Format == 2:
                cd1, cd2 = st.ClassDef1.classDefs, st.ClassDef2.classDefs
                shadow = [g for g in cov if g in rows]
                if shadow:
                    members = defaultdict(list)
                    for g in order:
                        members[cd2.get(g, 0)].append(g)
                    for g in shadow:
                        for c2, rec in enumerate(st.Class1Record[cd1.get(g, 0)].Class2Record):
                            if _nonzero(rec.Value1) or _nonzero(getattr(rec, "Value2", None)):
                                compare(g, members[c2], _value(rec.Value1))
                for g in cov:
                    if g not in rows:
                        rows[g] = ([_value(rec.Value1) for rec in st.Class1Record[cd1.get(g, 0)].Class2Record], cd2)
    return hidden, firsts


def _nonzero(value):
    if value is None:
        return False
    return any(getattr(value, a, 0) for a in ("XPlacement", "YPlacement", "XAdvance", "YAdvance")) or \
        any(getattr(value, a, None) is not None for a in ("XPlaDevice", "YPlaDevice", "XAdvDevice", "YAdvDevice"))


@check(id="layout.legacy_kern", category="D", scope="file", applies=lambda v: sfnt(v) and v.lineage != "Web",
       title="Legacy kern table for Word",
       classification="OpenType layout / Kerning / Legacy kern table",
       what="an installable font with GPOS kerning also carries a legacy 'kern' table",
       basis="Microsoft Word kerns only from the "
             "legacy 'kern' table; with GPOS alone the text in Word is not kerned. 'kern' holds no class kerning, "
             "so it is a flattened copy of the GPOS pairs.",
       fix="Export a legacy kern table as well (flattened pairs), at least for the Desktop build.",
       severity="low", action="confirm",
       symptoms=("Word: text set in the font is not kerned",))
def legacy_kern(v):
    pairs = (v.facts.get("layout") or {}).get("kern_pairs")
    gpos = (v.facts.get("layout") or {}).get("GPOS") or {}
    if pairs is None and "kern" in gpos.get("features", []):
        yield Hit(key="no legacy kern table", measured="GPOS kerning only", expected="also a 'kern' table",
                  summary="GPOS kerning but no legacy 'kern' table (Word will not kern)")


@check(id="layout.aalt", category="D", scope="file", applies=sfnt,
       title="aalt offers every alternate",
       classification="OpenType layout / GSUB aalt / Missing alternates",
       what="every single or alternate substitution of other features (input → output) is also offered by aalt",
       basis="InDesign's glyph panel offers alternates from aalt only.",
       fix="Let the export rebuild aalt from all features with alternates.", severity="low", action="confirm",
       symptoms=("InDesign: the glyph panel does not offer these alternates",))
def aalt(v):
    if "GSUB" not in v.font:
        return
    table = v.font["GSUB"].table
    if not _feature_lookups(table, "aalt"):
        return
    lookups = _lookups(table)

    def pairs(indices):
        out = set()
        for i in indices:
            ltype, subs = lookups[i]
            for st in subs:
                if ltype == 1:
                    out.update(st.mapping.items())
                elif ltype == 3:
                    out.update((g, a) for g, alts in st.alternates.items() for a in alts)
        return out

    in_aalt = pairs(_feature_lookups(table, "aalt"))
    others = pairs(_feature_lookups(table, exclude=NOT_IN_AALT))
    missing = sorted(others - in_aalt)
    if missing:
        yield Hit(key="substitutions missing from aalt", measured=f"{len(missing)} pairs", expected="0",
                  glyphs=[f"{glyph_label(v, a)} → {glyph_label(v, b)}" for a, b in missing], names=[b for _, b in missing],
                  places=[place(b, note=f"alternate of {glyph_label(v, a)}") for a, b in missing[:CANDIDATES]],
                  summary=f"{len(missing)} substitution{'s' if len(missing) != 1 else ''} of other features {'are' if len(missing) != 1 else 'is'} not offered by aalt")


@check(id="layout.marks", category="D", scope="file", applies=sfnt,
       title="Combining marks are positioned",
       classification="OpenType layout / GPOS mark / Mark attachment",
       what="a font with combining marks in its cmap has a GPOS 'mark' feature, no vowel is left without anchors while the others have them, and "
            "no common mark attaches to nothing",
       basis="Without 'mark', a base and a combining mark that have no ready letter in the font stack at the mark's default "
             "position; pairs that do have one (e + acute) are replaced by it and look right.",
       fix="Add anchors (top, bottom…) to bases and marks so the export builds mark/mkmk.", severity="low", action="confirm",
       symptoms=("All applications: decomposed accents sit in the wrong place, e.g. in Vietnamese or NFD-normalized text",))
def marks(v):
    combining = [cp for cp in v.cmap if 0x300 <= cp <= 0x36F and unicodedata.category(chr(cp)) == "Mn"]
    feats = ((v.facts.get("layout") or {}).get("GPOS") or {}).get("features", [])
    if combining and "mark" not in feats:
        yield Hit(key="no mark feature", measured=f"{len(combining)} combining marks, no 'mark'", expected="'mark' feature",
                  severity="medium" if len(combining) >= 5 else None, action=None if len(combining) >= 5 else "ok",
                  summary=f"{len(combining)} combining marks but no GPOS 'mark' feature")
    elif combining:
        yield from _left_without_anchors(v, combining)


VOWELS = ("AEIOU", "aeou", "АЕИОУЫЭЮЯ", "аеиоуыэюя", "ΑΕΗΟΥΩ", "αεηουω")
EVERYDAY = {*range(0x300, 0x30D), 0x30F, 0x311, 0x323, 0x326, 0x327, 0x328, 0x32E, 0x331}


def _left_without_anchors(v, combining):
    """Vowels that take no mark while the others do, and common marks that attach to nothing."""
    bases, marked = set(), set()
    table = v.font["GPOS"].table
    lookups = _lookups(table)
    for i in _feature_lookups(table, "mark"):
        kind, subs = lookups[i]
        for st in subs if kind in (4, 5) else ():
            marked.update(st.MarkCoverage.glyphs)
            bases.update((st.BaseCoverage if kind == 4 else st.LigatureCoverage).glyphs)
    if not bases:
        return
    lost = []
    for vowels in VOWELS:
        here = [v.cmap[ord(c)] for c in vowels if ord(c) in v.cmap]
        without = [g for g in here if g not in bases]
        if 0 < len(without) <= 2 and len(here) - len(without) >= 3:
            lost += without
    if lost:
        yield Hit(key="letters without anchors", measured=f"{len(lost)} letters", expected="anchors, as on the other vowels", names=lost, glyphs=[glyph_label(v, g) for g in lost],
                  places=[place(g, note="takes no mark") for g in lost[:CANDIDATES]], summary=f"{_said(v, lost)}: no anchors for marks, the other vowels have them")
    common = [cp for cp in combining if cp in EVERYDAY]
    loose = [cp for cp in common if v.cmap[cp] not in marked]
    if loose and len(loose) < 0.5 * len(common):
        names = [v.cmap[cp] for cp in loose]
        yield Hit(key="marks without anchors", measured=f"{len(loose)} of {len(common)} common marks", expected="an anchor on each", names=names, glyphs=[glyph_label(v, g) for g in names],
                  summary=f"{len(loose)} combining mark{'s' if len(loose) != 1 else ''} attach{'es' if len(loose) == 1 else ''} to no letter: "
                          + ", ".join(unicodedata.name(chr(cp)).replace("COMBINING ", "").lower() for cp in loose[:5]))
