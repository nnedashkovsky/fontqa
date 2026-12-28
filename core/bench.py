"""The test bench: what a font does with a text, and why.

The browser can draw a text with a font, but not say which glyph it took, what a feature replaced or where a kerning
value came from. These functions answer that from the same tables the checks read, with HarfBuzz for what really
happens. They return plain data; the page draws it. The terminal and the browser give the same answers.

`call(name, path, facts, args)` is the one door the page uses. Fonts stay open between calls (a keystroke must not
parse a font again) up to OPEN_BYTES of files.
"""

import io
import unicodedata
from collections import OrderedDict, defaultdict

from fontTools import unicodedata as ucd
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen

from .checks.layout import _hidden_pairs, _lookups, _nonzero
from .family import _pair_values
from .figures import _box, _cell, _outline
from .fontview import FontView

OPEN_BYTES = 40_000_000   # font files kept open
TEXT = 600                # characters of a text that are shaped
SHOWN = 80                # substitutions of one feature sent at once
MEMBERS = 60              # glyphs of a kerning class sent

FEATURE_NAMES = {
    "aalt": "All alternates", "afrc": "Alternative fractions", "c2pc": "Petite caps from capitals", "c2sc": "Small caps from capitals",
    "calt": "Contextual alternates", "case": "Case-sensitive forms", "ccmp": "Composition", "clig": "Contextual ligatures",
    "cpsp": "Capital spacing", "cswh": "Contextual swash", "dlig": "Discretionary ligatures", "dnom": "Denominators",
    "fina": "Final forms", "frac": "Fractions", "hist": "Historical forms", "hlig": "Historical ligatures", "init": "Initial forms",
    "isol": "Isolated forms", "kern": "Kerning", "liga": "Standard ligatures", "lnum": "Lining figures", "locl": "Localized forms",
    "mark": "Mark positioning", "medi": "Medial forms", "mkmk": "Mark to mark", "numr": "Numerators", "onum": "Oldstyle figures",
    "ordn": "Ordinals", "ornm": "Ornaments", "pcap": "Petite caps", "pnum": "Proportional figures", "rlig": "Required ligatures",
    "rvrn": "Variation alternates", "salt": "Stylistic alternates", "sinf": "Scientific inferiors", "smcp": "Small caps",
    "ss": "Stylistic set", "cv": "Character variant", "subs": "Subscript", "sups": "Superscript", "swsh": "Swash", "titl": "Titling",
    "tnum": "Tabular figures", "unic": "Unicase", "zero": "Slashed zero", "vert": "Vertical forms", "vrt2": "Vertical forms, rotated",
    "fwid": "Full widths", "hwid": "Half widths", "palt": "Proportional alternate widths", "halt": "Alternate half widths",
    "jp78": "JIS78 forms", "jp83": "JIS83 forms", "jp90": "JIS90 forms", "jp04": "JIS2004 forms", "trad": "Traditional forms",
    "smpl": "Simplified forms", "hojo": "Hojo kanji forms", "nlck": "NLC kanji forms", "ruby": "Ruby forms", "curs": "Cursive positioning",
}
SAMPLES = {"frac": "1/2 3/4 5/8 10/25", "afrc": "1/2 3/4 5/8 10/25", "ordn": "1a 2o 3a No 1st 2nd", "kern": "AVATAR To. We Ly “A”"}  # a feature of a pattern
GDEF_CLASS = {1: "base", 2: "ligature", 3: "mark", 4: "component"}


# ------------------------------------------------------------------ open fonts

_OPEN = OrderedDict()  # path -> _Font
_FACTS = {}


class _Font:
    def __init__(self, path, facts):
        self.view = FontView(path, facts)
        self.size = facts.get("size") or 0
        self._memo = {}
        self._hb = None

    def memo(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    @property
    def font(self):
        return self.view.font

    @property
    def axes(self):
        return {a["tag"]: a["default"] for a in (self.view.facts.get("variation") or {}).get("axes", [])}

    def place(self, location):
        """The full location: what is given, defaults for the other axes; None for a static font."""
        return {t: float((location or {}).get(t, d)) for t, d in self.axes.items()} or None

    def glyph_set(self, location=None):
        loc = self.place(location)
        if loc is None or loc == {t: float(d) for t, d in self.axes.items()}:
            return self.view.glyph_set
        key = tuple(sorted(loc.items()))
        if self._memo.get("at") != key:
            self._memo["at"], self._memo["glyphs at"] = key, self.font.getGlyphSet(location=loc)
        return self._memo["glyphs at"]

    def hb(self, location=None):
        import uharfbuzz as hb
        if self._hb is None:
            with open(self.view.path, "rb") as fh:
                data = fh.read()
            if data[:4] in (b"wOFF", b"wOF2"):  # HarfBuzz reads bare sfnt only
                from fontTools.ttLib import TTFont
                font, buf = TTFont(io.BytesIO(data)), io.BytesIO()
                font.flavor = None
                font.save(buf)
                data = buf.getvalue()
            self._hb = hb.Font(hb.Face(hb.Blob(data)))
        loc = self.place(location)
        if loc:
            self._hb.set_variations(loc)
        return self._hb


def _open(path, facts=None):
    if facts is not None:
        _FACTS[path] = facts
    if path not in _OPEN:
        _OPEN[path] = _Font(path, _FACTS[path])
    _OPEN.move_to_end(path)
    while len(_OPEN) > 1 and sum(f.size for f in _OPEN.values()) > OPEN_BYTES:
        _OPEN.popitem(last=False)
    return _OPEN[path]


def reset():
    """Another set of files: the same path may now be another font."""
    _OPEN.clear()
    _FACTS.clear()


def call(name, path, facts=None, args=None):
    return CALLS[name](_open(path, facts), **(args or {}))


# ------------------------------------------------------------------ shaping

def _runs(text):
    """(start, text, script) runs. Browsers shape script by script; neutral characters go with what stands before them."""
    scripts, last = [], None
    for ch in text:
        s = ucd.script(ch)
        if s not in ("Zyyy", "Zinh", "Zzzz"):
            last = s
        scripts.append(last)
    first = next((s for s in scripts if s), "Latn")
    out = []
    for i, s in enumerate(scripts):
        s = s or first
        if out and out[-1][2] == s:
            out[-1][1] += text[i]
        else:
            out.append([i, text[i], s])
    return [tuple(r) for r in out]


def shape(f, text, features=None, location=None, lang=None):
    """Glyphs of a text in reading order: [{"g": name, "c": index of its character, "ax", "dx", "dy", "script", "rtl"}]."""
    import uharfbuzz as hb
    from .hbshim import rows
    order = f.view.glyph_order
    font, out = f.hb(location), []
    for start, part, script in _runs(text[:TEXT]):
        buf = hb.Buffer()
        buf.add_str(part)
        buf.script = script
        rtl = ucd.script_horizontal_direction(script, "LTR") == "RTL"
        buf.direction = "rtl" if rtl else "ltr"
        if lang:
            buf.language = lang
        buf.guess_segment_properties()
        hb.shape(font, buf, features or {})
        # the browser's build counts UTF-16 units, the terminal's code points
        index = [i for i, ch in enumerate(part) for _ in range(2 if ord(ch) > 0xFFFF else 1)] if hasattr(buf, "_flat") else None
        got = [{"g": order[gid], "c": start + (index[c] if index else c), "ax": ax, "dx": dx, "dy": dy, "script": script, "rtl": rtl}
               for gid, c, ax, _, dx, dy in rows(buf)]
        out.extend(reversed(got) if rtl else got)
    return out


# ------------------------------------------------------------------ glyphs

def index(f):
    """Every glyph of the font in its order: [name, code points, advance width, class]."""
    v = f.view
    codes = defaultdict(list)
    for cp, g in sorted(v.cmap.items()):
        codes[g].append(cp)
    classes = _gdef(f)
    m = v.facts["metrics"]
    return {"upm": m["upm"], "axes": (v.facts.get("variation") or {}).get("axes", []), "lines": _lines(v),
            "glyphs": [[g, codes.get(g, []), v.widths.get(g, 0), GDEF_CLASS.get(classes.get(g), "")] for g in v.glyph_order]}


def _gdef(f):
    def compute():
        table = f.font["GDEF"].table if "GDEF" in f.font else None
        return dict(table.GlyphClassDef.classDefs) if table and getattr(table, "GlyphClassDef", None) else {}
    return f.memo("gdef", compute)


def _lines(v):
    """The horizontal lines a glyph is seen against: [name, y]."""
    m = v.facts["metrics"]
    out = [["ascender", (m.get("typo") or m["hhea"])[0]], ["cap height", m.get("cap_height")], ["x-height", m.get("x_height")],
           ["baseline", 0], ["descender", (m.get("typo") or m["hhea"])[1]]]
    return [x for x in out if x[1] is not None and (x[1] or x[0] == "baseline")]


def outlines(f, names, location=None):
    """Outlines of some glyphs: {name: {"d": SVG path, "box", "w"}}."""
    gs, out = f.glyph_set(location), {}
    for g in names[:400]:
        if g in gs:
            d, bounds = _outline(gs, g)
            out[g] = {"d": d, "box": _box(bounds), "w": round(gs[g].width, 1)}
    return out


def glyph(f, name, location=None):
    """Everything about one glyph: outline with nodes, metrics, codes, components, anchors, and how it is reached."""
    v, gs = f.view, f.glyph_set(location)
    d, bounds = _outline(gs, name)
    width = round(gs[name].width, 1)
    cps = sorted(cp for cp, g in v.cmap.items() if g == name)
    own = RecordingPen()
    gs[name].draw(own)
    rec = DecomposingRecordingPen(gs)
    gs[name].draw(rec)
    nodes, handles, contours = _nodes(rec.value)
    goes, comes = [], []
    for tag, kind, ins, outs, _ in _substitutions(f):
        if tag == "aalt":
            continue
        if name in ins and len(goes) < 60:
            goes.append({"tag": tag, "kind": kind, "in": list(ins), "out": list(outs)})
        if name in outs and len(comes) < 60:
            comes.append({"tag": tag, "kind": kind, "in": list(ins), "out": list(outs)})
    return {"name": name, "gid": v.font.getGlyphID(name), "codes": [[cp, unicodedata.name(chr(cp), "")] for cp in cps],
            "d": d, "box": _box(bounds), "w": width, "nodes": nodes, "handles": handles, "contours": contours,
            "lsb": round(bounds[0], 1) if bounds else None, "rsb": round(width - bounds[2], 1) if bounds else None,
            "class": GDEF_CLASS.get(_gdef(f).get(name), ""), "lines": _lines(v),
            "components": [args[0] for op, args in own.value if op == "addComponent"], "anchors": _anchors(f, name),
            "becomes": goes, "made_by": comes}


def beside(f, items, location=None):
    """Glyphs of this style, to stand beside the same ones of the other styles. An item: {"of": code points or glyph names, "how"}, where
    "kern" sets a pair with its kerning and "set" puts a mark where the anchors of the letter have it (core/odd.py makes such items).

    The drawing comes in thousandths of the em, the numbers in the units of the font; None where the font lacks a glyph."""
    v, gs, out = f.view, f.glyph_set(location), []
    for item in items[:400]:
        names = [v.cmap.get(g) if isinstance(g, int) else g for g in item["of"]]
        if not all(g in gs for g in names):
            out.append(None)
            continue
        kern = _kern_between(f, item["of"], names, location) if item.get("how") == "kern" else None
        cell = _cell(v, {"glyphs": names, "set": item.get("how") == "set", "kern": kern}, gs)
        out.append({**{k: cell[k] for k in ("items", "k", "left", "width", "low", "high")}, "kern": kern, "sides": [_sides(gs, g) for g in names]})
    return out


def _sides(gs, name):
    """[advance width, left side bearing, right side bearing]; the last two None for a glyph without a drawing."""
    bounds, w = _outline(gs, name)[1], gs[name].width
    return [round(w, 1)] + ([round(bounds[0], 1), round(w - bounds[2], 1)] if bounds else [None, None])


def _kern_between(f, of, names, location):
    if all(isinstance(g, int) for g in of):
        pairs = kerning(f, "".join(map(chr, of)), location)["pairs"]
        if len(pairs) == 1 and [pairs[0]["a"], pairs[0]["b"]] == names and pairs[0]["value"] is not None:
            return pairs[0]["value"]
    return _pair_values(f.view, set(names)).get(names[0], {}).get(names[-1], 0)  # no characters to type, or a feature takes them away


def _nodes(ops):
    """On-curve points, [handle, its point] lines and the number of contours of a recorded outline."""
    on, handles, contours, last = [], [], 0, None
    p = lambda pt: [round(pt[0], 1), round(pt[1], 1)]
    for op, args in ops:
        if op == "moveTo":
            contours += 1
        if op in ("moveTo", "lineTo"):
            on.append(p(args[0]))
            last = args[0]
        elif op == "curveTo":
            handles += [[p(args[0]), p(last)], [p(args[-2]), p(args[-1])]]
            on.append(p(args[-1]))
            last = args[-1]
        elif op == "qCurveTo":
            offs = [a for a in args[:-1] if a is not None]
            if args[-1] is None:  # a contour of handles only: its points lie between them
                contours += 1
                handles += [[p(a), p(a)] for a in offs]
                continue
            handles += [[p(a), p(a)] for a in offs]
            on.append(p(args[-1]))
            last = args[-1]
    seen, unique = set(), []
    for x in on:  # the start of a contour comes back at its end
        if tuple(x) not in seen:
            seen.add(tuple(x))
            unique.append(x)
    return unique[:2000], handles[:4000], contours


def _anchors(f, name):
    """Anchors of a glyph from GPOS: names are lost in a built font, so each says which marks it meets."""
    if "GPOS" not in f.font:
        return []
    out, seen = [], set()

    def add(anchor, role, others):
        if anchor is not None:
            key = (role, anchor.XCoordinate, anchor.YCoordinate)
            if key not in seen:
                seen.add(key)
                out.append({"at": [anchor.XCoordinate, anchor.YCoordinate], "role": role, "with": others[:12], "count": len(others)})

    for ltype, subs in f.memo("GPOS lookups", lambda: _lookups(f.font["GPOS"].table)):
        if ltype not in (4, 5, 6):
            continue
        for st in subs:
            marks, bases, array = ((st.MarkCoverage, st.BaseCoverage, st.BaseArray.BaseRecord) if ltype == 4 else
                                   (st.MarkCoverage, st.LigatureCoverage, st.LigatureArray.LigatureAttach) if ltype == 5 else
                                   (st.Mark1Coverage, st.Mark2Coverage, st.Mark2Array.Mark2Record))
            records = (st.Mark1Array if ltype == 6 else st.MarkArray).MarkRecord
            meets = lambda k: [g for g, r in zip(marks.glyphs, records) if r.Class == k]
            if name in bases.glyphs:
                rec = array[bases.glyphs.index(name)]
                lists = [rec.BaseAnchor] if ltype == 4 else [c.LigatureAnchor for c in rec.ComponentRecord] if ltype == 5 else [rec.Mark2Anchor]
                for anchors in lists:
                    for k, anchor in enumerate(anchors):
                        add(anchor, "takes", meets(k))
            if name in marks.glyphs:
                rec = records[marks.glyphs.index(name)]
                add(rec.MarkAnchor, "sits by", bases.glyphs)
    return out


# ------------------------------------------------------------------ features

def _substitutions(f):
    """[(feature, kind, input glyphs, output glyphs, only in context)] of GSUB, in the order of the tables, without repeats."""
    def compute():
        if "GSUB" not in f.font:
            return []
        table = f.font["GSUB"].table
        lookups = _lookups(table)
        out, seen = [], set()

        def read(tag, i, context, depth=0):
            ltype, subs = lookups[i]
            for st in subs:
                if ltype == 1:
                    rows = [("one to one", (a,), (b,)) for a, b in st.mapping.items()]
                elif ltype == 2:
                    rows = [("one to many", (a,), tuple(seq)) for a, seq in st.mapping.items()]
                elif ltype == 3:
                    rows = [("choice", (a,), tuple(alts)) for a, alts in st.alternates.items()]
                elif ltype == 4:
                    rows = [("ligature", (first, *lig.Component), (lig.LigGlyph,)) for first, ligs in st.ligatures.items() for lig in ligs]
                elif ltype == 8:
                    rows = [("one to one", (a,), (b,)) for a, b in zip(st.Coverage.glyphs, st.Substitute)]
                else:
                    if depth < 3:
                        for j in _nested(st):
                            read(tag, j, True, depth + 1)
                    continue
                for kind, ins, outs in rows:
                    if (tag, ins, outs) not in seen:
                        seen.add((tag, ins, outs))
                        out.append((tag, kind, ins, outs, context))
        for rec in (table.FeatureList.FeatureRecord if table.FeatureList else []):
            for i in rec.Feature.LookupListIndex:
                read(rec.FeatureTag, i, False)
        return out
    return f.memo("substitutions", compute)


def _nested(st):
    """Lookups a contextual subtable calls."""
    found = []

    def walk(obj, depth=0):
        if depth > 6 or obj is None:
            return
        if isinstance(obj, (list, tuple)):
            for x in obj:
                walk(x, depth + 1)
        elif hasattr(obj, "LookupListIndex") and hasattr(obj, "SequenceIndex"):
            found.append(obj.LookupListIndex)
        elif hasattr(obj, "__dict__"):
            for k, x in vars(obj).items():
                if "Rule" in k or "Class" in k and "Set" in k or "LookupRecord" in k:
                    walk(x, depth + 1)
    walk(st)
    return list(dict.fromkeys(found))


def feature_list(f):
    """The font's features with their names and how much each one holds."""
    count, context = defaultdict(int), set()
    for tag, _, _, _, ctx in _substitutions(f):
        count[tag] += 1
        if ctx:
            context.add(tag)
    out = {}
    for t in ("GSUB", "GPOS"):
        table = f.font[t].table if t in f.font else None
        for rec in (table.FeatureList.FeatureRecord if table and table.FeatureList else []):
            tag = rec.FeatureTag
            own = _own_name(f, rec) if tag not in out or not out[tag]["own"] else out[tag]["own"]
            out[tag] = {"tag": tag, "table": t, "own": own, "count": count.get(tag, 0), "context": tag in context,
                        "name": FEATURE_NAMES.get(tag) or (f"{FEATURE_NAMES[tag[:2]]} {int(tag[2:])}" if tag[:2] in ("ss", "cv") and tag[2:].isdigit() else tag)}
    return [out[t] for t in sorted(out)]


def _own_name(f, rec):
    """The name the designer gave a stylistic set or a character variant."""
    params = rec.Feature.FeatureParams
    nid = getattr(params, "UINameID", None) or getattr(params, "FeatUILabelNameID", None)
    return (f.font["name"].getDebugName(nid) or "") if nid else ""


def feature_rows(f, tag, start=0):
    """What a feature replaces, whatever the text: SHOWN rows from `start`, with the outlines to draw them."""
    rows = [r for r in _substitutions(f) if r[0] == tag]
    part = rows[start:start + SHOWN]
    choice = max((len(o) for _, k, _, o, _ in rows if k == "choice"), default=1)
    return {"total": len(rows), "choices": choice, "rows": [{"kind": k, "in": list(i), "out": list(o)[:8], "more": max(0, len(o) - 8), "context": c, "rtl": _is_rtl(f, i)} for _, k, i, o, c in part],
            "sample": SAMPLES.get(tag) or _sample(f, rows)}


def _is_rtl(f, glyphs):
    """Whether glyphs stand from right to left, by the characters they come from."""
    return any(unicodedata.bidirectional(chr(cp)) in ("R", "AL") for cp in map(f.view.char_of, glyphs) if cp)


def _sample(f, rows):
    """A text the feature has something to do in: the inputs of its first rows, as characters."""
    words, size = [], 0
    for _, _, ins, _, _ in rows:
        cps = [f.view.char_of(g) for g in ins]
        if all(cps) and size < 60 and unicodedata.category(chr(cps[0]))[0] not in "MZC":
            word = "".join(map(chr, cps))
            if word not in words:
                words.append(word)
                size += len(word)
    single = all(len(w) == 1 for w in words)
    return ("" if single else " ").join(words)


def before_after(f, text, tag, value=1, location=None, lang=None):
    """A text with a feature off and on, cut where both agree on a boundary: [{"text", "off": [glyphs], "on": [glyphs], "change"}].

    "glyphs": other glyphs; "moved": the same ones in another place or width; "": nothing.
    """
    off = shape(f, text, {tag: 0}, location, lang)
    on = shape(f, text, {tag: int(value)}, location, lang)
    cuts = sorted({x["c"] for x in off} & {x["c"] for x in on} | {0})
    ends = cuts[1:] + [len(text[:TEXT])]
    out = []
    for a, b in zip(cuts, ends):
        one, two = ([x for x in side if a <= x["c"] < b] for side in (off, on))
        pos = lambda side: [(x["ax"], x["dx"], x["dy"]) for x in side]
        change = "glyphs" if [x["g"] for x in one] != [x["g"] for x in two] else "moved" if pos(one) != pos(two) else ""
        out.append({"text": text[a:b], "off": _brief(one), "on": _brief(two), "change": change, "rtl": any(x["rtl"] for x in two)})
    return {"parts": out, "width": [sum(x["ax"] for x in off), sum(x["ax"] for x in on)]}


def _brief(glyphs):
    return [{k: x[k] for k in ("g", "ax", "dx", "dy")} for x in glyphs]


# ------------------------------------------------------------------ kerning

def kerning(f, text, location=None, lang=None):
    """The kerning between neighbouring glyphs of a text: what HarfBuzz applies, and the rules in the font behind it.

    [{"a", "b": glyphs, "at": [character index of each], "text", "value": applied, "sources": [...], "hidden": [...]}]
    A source is a pair list or a class subtable; it holds the value written in the font (the default one of a variable
    font). `hidden` are values for the same pair further down the same lookup, where no program looks any more.
    """
    text = text[:TEXT]
    with_kern, without = shape(f, text, {"kern": 1}, location, lang), shape(f, text, {"kern": 0}, location, lang)
    same = [x["g"] for x in with_kern] == [x["g"] for x in without]
    marks = {g for g, k in _gdef(f).items() if k == 3}
    letters = [i for i, x in enumerate(with_kern) if x["g"] not in marks]
    out = []
    for i, j in zip(letters, letters[1:]):
        a, b = with_kern[i], with_kern[j]
        if a["script"] != b["script"]:
            continue  # shaped apart: no rule can reach across
        sources, hidden = _rules(f, a["g"], b["g"], a["script"], crossed=j > i + 1)
        end = next((x["c"] for x in with_kern[j + 1:] if x["c"] > b["c"]), len(text))
        # what the eye sees: how much nearer the right glyph of the two comes to the left one. An engine may put a kern
        # on the first advance, on a placement (right-to-left), or half on each glyph (the old kern table).
        left, right = (j, i) if a["rtl"] else (i, j)
        moved = lambda n, key: with_kern[n][key] - without[n][key]
        value = moved(left, "ax") - moved(left, "dx") + moved(right, "dx") if same else None
        out.append({"a": a["g"], "b": b["g"], "at": [a["c"], b["c"]], "text": text[a["c"]:end], "rtl": a["rtl"], "value": value,
                    "sources": sources, "hidden": hidden})
    return {"pairs": out, "table": "GPOS" if _has_kern(f) else "kern" if "kern" in f.font else ""}


def hidden_pairs(f):
    """A text of pairs whose written value never applies, for the finding layout.kern_shadowed."""
    pairs = []
    if "GPOS" in f.font:
        _hidden_pairs(f.view, pairs)
    words = []
    for a, b in pairs:
        cps = f.view.char_of(a), f.view.char_of(b)
        if all(cps) and unicodedata.category(chr(cps[1]))[0] not in "MC" and len(words) < 40:
            words.append("".join(map(chr, cps)))
    return {"text": " ".join(words)}


def _has_kern(f):
    return "kern" in ((f.view.facts.get("layout") or {}).get("GPOS") or {}).get("features", [])


def _kern_lookups(f, script):
    """Lookups of the kern feature as a program finds them for a script: its own record, else DFLT, else latn."""
    def compute():
        table = f.font["GPOS"].table
        records = {r.ScriptTag.strip(): r.Script for r in (table.ScriptList.ScriptRecord if table.ScriptList else [])}
        for tag in [t.strip() for t in ucd.ot_tags_from_script(script)] + ["DFLT", "dflt", "latn"]:
            if tag in records:
                system = records[tag].DefaultLangSys
                feats = [table.FeatureList.FeatureRecord[i] for i in system.FeatureIndex] if system else []
                return sorted({i for r in feats if r.FeatureTag == "kern" for i in r.Feature.LookupListIndex})
        return []
    return f.memo(("kern lookups", script), compute)


def _rules(f, a, b, script, crossed=False):
    """(rules that answer for a pair, rules it never gets to)."""
    if not _has_kern(f):
        if "kern" not in f.font:
            return [], []
        values = [t.kernTable.get((a, b)) for t in f.font["kern"].kernTables if hasattr(t, "kernTable")]
        return [{"kind": "table", "value": v, "varies": False} for v in values if v is not None], []
    lookups = f.memo("GPOS lookups", lambda: _lookups(f.font["GPOS"].table))
    raw = f.font["GPOS"].table.LookupList.Lookup
    sources, hidden = [], []
    for i in _kern_lookups(f, script):
        ltype, subs = lookups[i]
        if ltype != 2 or crossed and not (raw[i].LookupFlag & 8 or getattr(raw[i], "MarkFilteringSet", None) is not None):
            continue
        answered = False
        for k, st in enumerate(subs):
            rule = _pair_rule(f, (i, k), st, a, b)
            if rule is None:
                continue
            rule.update(lookup=i, subtable=k)
            if not answered:
                sources.append(rule)
                answered = True
            elif rule["value"] or rule["varies"]:
                hidden.append(rule)
    return sources, hidden


def _pair_rule(f, key, st, a, b):
    first = f.memo(("cov", key), lambda: {g: n for n, g in enumerate(st.Coverage.glyphs)})
    if a not in first:
        return None
    if st.Format == 1:
        rec = f.memo(("set", key, a), lambda: {r.SecondGlyph: r for r in st.PairSet[first[a]].PairValueRecord}).get(b)
        return None if rec is None else {"kind": "pair", "value": _advance(rec.Value1), "varies": _varies(rec.Value1)}
    one, two = st.ClassDef1.classDefs, st.ClassDef2.classDefs
    c1, c2 = one.get(a, 0), two.get(b, 0)
    rec = st.Class1Record[c1].Class2Record[c2]
    left = f.memo(("left", key, c1), lambda: [g for g in st.Coverage.glyphs if one.get(g, 0) == c1])
    right = f.memo(("right", key, c2), lambda: [g for g in f.view.glyph_order if two.get(g, 0) == c2] if c2 else [])
    return {"kind": "class", "value": _advance(rec.Value1), "varies": _varies(rec.Value1), "empty": not _nonzero(rec.Value1),
            "left": left[:MEMBERS], "lefts": len(left), "right": right[:MEMBERS], "rights": len(right), "rest": c2 == 0}


def _advance(value):
    return (getattr(value, "XAdvance", 0) or 0) if value is not None else 0


def _varies(value):
    return value is not None and getattr(value, "XAdvDevice", None) is not None


# ------------------------------------------------------------------ a line of text as outlines

def line(f, text, location=None, features=None, lang=None):
    """A text set in one line: outlines and where each stands. For laying one font over another."""
    gs, x, out, shapes = f.glyph_set(location), 0, [], {}
    glyphs, seen = [], []
    for g in shape(f, text[:120], features, location, lang) + [None]:  # as they stand on the line, left to right
        if g and g["rtl"]:
            seen.insert(0, g)
            continue
        glyphs += seen + ([g] if g else [])
        seen = []
    for g in glyphs:
        if g["g"] not in shapes:
            d, bounds = _outline(gs, g["g"])
            shapes[g["g"]] = {"d": d, "box": _box(bounds)}
        out.append({"g": g["g"], "c": g["c"], "x": x + g["dx"], "y": g["dy"], "ax": g["ax"]})
        x += g["ax"]
    return {"glyphs": out, "shapes": shapes, "width": x, "upm": f.view.facts["metrics"]["upm"], "lines": _lines(f.view), "rtl": any(g["rtl"] for g in glyphs)}


def _samples(f):
    from .samples import samples
    return samples(f.view)


CALLS = {"index": index, "outlines": outlines, "beside": beside, "glyph": glyph, "features": feature_list, "feature_rows": feature_rows,
         "before_after": before_after, "kerning": kerning, "hidden_pairs": hidden_pairs, "line": line, "samples": _samples}
