"""What changed between two builds of a font, and what the change does to documents set with the old one.

Each side is a set of fonts or a snapshot of one (core/snapshot.py). Styles are paired by name; glyphs by name and code;
kerning by the value a pair really gets, so another way of writing the same thing is no change. With the fonts of both
sides at hand, redrawn glyphs come with both drawings and the longest way a point moved.
"""

import datetime
import math
import re
import unicodedata

from fontTools.pens.svgPathPen import SVGPathPen

from . import charsets, languages, snapshot
from .samples import SENTENCES

SCHEMA = "fontqa/changes 1"
LEVELS = {"breaks": "Breaks documents", "moves": "Moves text", "note": "Worth knowing"}
DRAWN = 400          # glyphs drawn in a report, shared out between the styles
LISTED = 60          # kerning groups, substitutions and marks listed for a style
GENERIC = re.compile(r"^(cid\d+|glyph\d+|gid\d+|\.null|index\d+)$")
FS_TYPE = {0: "Installable", 8: "Editable", 4: "Preview and print", 2: "Restricted"}
STRICT = {0: 0, 8: 1, 4: 2, 2: 3}
NAMES = {"1": "Family (ID 1)", "2": "Style (ID 2)", "3": "Unique ID (ID 3)", "4": "Full name (ID 4)", "5": "Version (ID 5)", "6": "PostScript name (ID 6)",
         "16": "Typographic family (ID 16)", "17": "Typographic style (ID 17)", "0": "Copyright", "7": "Trademark", "8": "Manufacturer",
         "9": "Designer", "10": "Description", "11": "Vendor URL", "12": "Designer URL", "13": "Licence", "14": "Licence URL"}
STYLE = {"weight_class": "Weight class", "width_class": "Width class", "italic_angle": "Italic angle", "fixed_pitch": "Fixed pitch", "fs_selection": "Style bits (fsSelection)",
         "mac_style": "Style bits (macStyle)", "fs_type": "Embedding (fsType)", "vendor": "Vendor ID", "revision": "Font revision"}
METRICS = {"upm": "Units per em", "hhea": "hhea ascender, descender, gap", "typo": "typo ascender, descender, gap", "win": "win ascent, descent", "x_height": "x-height",
           "cap_height": "Cap height", "underline": "Underline position, thickness", "strikeout": "Strikeout size, position", "caret": "Caret slope"}


class Side:
    """One build: its styles, measured when they are asked for."""

    def __init__(self, views=None, result=None, saved=None):
        self.views = {v.rel: v for v in views or []}
        self.saved = snapshot.check(saved) if saved is not None else None
        if self.saved:
            self.styles = {}
            for s in self.saved["styles"]:
                self.styles.setdefault(s["label"], {})[s["kind"]] = s
            self.files, self.findings = self.saved["files"], self.saved["findings"]
        else:
            facts = [v.facts for v in self.views.values()]
            self.styles = {s["label"]: s["facts"] for s in snapshot.styles(facts)}
            self.files, self.findings = sorted(self.views), snapshot.findings(result, facts)

    def brief(self, name, kind=None):
        """What is known without measuring: facts of a font, or the record of a snapshot."""
        found = self.styles[name]
        return found[kind] if kind else next(iter(found.values()))

    def view(self, name, kind):
        return None if self.saved else self.views[self.styles[name][kind]["path"]]

    def full(self, name, kind, tick=None, like=None, known=None):
        return self.styles[name][kind] if self.saved else snapshot.measure(self.view(name, kind), tick, like, known)


def _names(rec):
    n = rec["names"]
    return n.get("windows", {}) if "windows" in n else n


def _variable(rec):
    return bool(rec.get("axes") or rec.get("variation"))


# ------------------------------------------------------------------ pairs of styles

def pair(old, new):
    """([(old label, new label)], [gone], [added]): by name, then by PostScript name, file name, and the only style of that name."""
    left, right, out = set(old.styles), set(new.styles), []

    def by(key):
        a, b = {}, {}
        for side, names, found in ((old, left, a), (new, right, b)):
            for n in names:
                rec = side.brief(n)
                k = key(n, rec)
                if k:
                    found.setdefault((k, _variable(rec)), []).append(n)
        for k in sorted(a.keys() & b.keys(), key=str):
            if len(a[k]) == len(b[k]) == 1:
                out.append((a[k][0], b[k][0]))
                left.discard(a[k][0])
                right.discard(b[k][0])

    stem = lambda path: re.sub(r"\.[^.]+$", "", path.split("/")[-1]).lower()
    by(lambda n, r: n)
    by(lambda n, r: n.replace(" (source)", ""))  # a source against the font built of it
    by(lambda n, r: _names(r).get("6"))
    by(lambda n, r: stem(r["path"]))
    by(lambda n, r: r["style"].get("subfamily"))
    return sorted(out, key=lambda p: p[1]), sorted(left), sorted(right)


# ------------------------------------------------------------------ pairs of glyphs

def match(old, new, whole=None):
    """({old name: new name}, [gone], [added]).

    By name where the codes agree, then by code (a glyph may have been renamed), then by name alone. A name that is only a
    number (cid00123) says nothing of the glyph: without a code such glyphs are matched by drawing and width.
    `whole(side, name)`: measures a drawing of which only the bytes were compared (snapshot.full).
    """
    out, taken = {}, set()

    def put(a, b):
        out[a] = b
        taken.add(b)
    for name, g in old.items():
        if name in new and (set(g[0]) & set(new[name][0]) or not g[0] and not new[name][0] and not GENERIC.match(name)):
            put(name, name)
    holder = {cp: n for n, g in new.items() for cp in g[0]}
    for name, g in old.items():
        if name not in out:
            other = next((holder[cp] for cp in g[0] if cp in holder and holder[cp] not in taken), None)
            if other:
                put(name, other)
    for name in old:
        if name not in out and name in new and name not in taken and not GENERIC.match(name):
            put(name, name)
    for measured in (False, True) if whole else (False,):  # by the bytes first, then what is left by the drawing
        rest_a, rest_b = {}, {}
        for n, side, rest, done in ((0, old, rest_a, out), (1, new, rest_b, taken)):
            for name, g in side.items():
                if name not in done and not g[0]:
                    if measured:
                        g = whole(n, name)
                    rest.setdefault((g[1], g[2]), []).append(name)
        for k, a in rest_a.items():
            for x, y in zip(a, rest_b.get(k, [])):
                put(x, y)
    if len(old) == len(new):  # the same number of glyphs: what is left kept its place
        for name in old:
            if name not in out and name in new and name not in taken:
                put(name, name)
    return out, [n for n in old if n not in out], [n for n in new if n not in taken]


# ------------------------------------------------------------------ glyphs

def _moved(a, b):
    """The longest way a point went between two drawings of the same build of contours; None when the build differs."""
    if [[s[0] for s in c] for c in a] != [[s[0] for s in c] for c in b] or [[len(s) for s in c] for c in a] != [[len(s) for s in c] for c in b]:
        return None
    return max((math.dist(p, q) for c, d in zip(a, b) for s, t in zip(c, d) for p, q in zip(s[1:], t[1:])), default=0)


def _shift(gs_a, a, gs_b, b):
    one, two = snapshot.contours(gs_a, a), snapshot.contours(gs_b, b)
    found = [d for d in (_moved(one, two), _moved(*(sorted(map(snapshot.turned, x)) for x in (one, two)))) if d is not None]
    return round(min(found), 1) if found else None


def _path(gs, name):
    pen = SVGPathPen(gs, ntos=lambda x: str(round(x, 1)).removesuffix(".0"))
    gs[name].draw(pen)
    return pen.getCommands()


def _far(a, b, slack):
    return (a is None) != (b is None) or a is not None and any(abs(x - y) > slack for x, y in zip(a, b))


def _glyphs(a, b, names, k, exact, sources, whole):
    """(redrawn {new name: where}, widths [[new name, old, new]]): `k` scales the old units, `exact`: hashes can be compared."""
    redrawn, widths = {}, []
    for x, y in names.items():
        g, h = a["glyphs"][x], b["glyphs"][y]
        if exact:
            changed = g[2] != h[2] and whole(0, x)[2] != whole(1, y)[2]
        else:  # other curves or other units: the box, and the area where neither side has overlaps to count twice
            box = g[3] and [v * k for v in g[3]]
            changed = _far(box, h[3], 2 * max(k, 1)) or not sources and abs(g[4] * k * k - h[4]) > max(0.01 * h[4], 200)
        if changed:
            redrawn[y] = ""
        if abs(g[1] * k - h[1]) >= (0.5 if k == 1 else 1):
            widths.append([y, round(g[1] * k), h[1]])
    places = [p for p in a["ends"] if p in b["ends"]]
    if exact:
        for place in places:
            one, two = a["ends"][place], b["ends"][place]
            for x, y in names.items():
                if y not in redrawn and one[x][1] != two[y][1]:
                    redrawn[y] = place
        known = {w[0] for w in widths}
        for place in places:
            one, two = a["ends"][place], b["ends"][place]
            for x, y in names.items():
                if y not in known and abs(one[x][0] - two[y][0]) >= 1:
                    known.add(y)
                    widths.append([y, one[x][0], two[y][0], place])
    return redrawn, widths


# ------------------------------------------------------------------ kerning, substitutions, marks

class Kern:
    def __init__(self, data):
        self.left = {g: n for n, gs in enumerate(data["left"]) for g in gs}
        self.right = {g: n for n, gs in enumerate(data["right"]) for g in gs}
        self.cells = {(a, b): v for a, b, v in data["cells"]}

    def __call__(self, a, b):
        return self.cells.get((self.left.get(a), self.right.get(b)), 0)


def _kerning(a, b, names, k):
    """[{"left": [glyphs], "right": [glyphs], "old", "new"}], the largest groups of changes first, and the number of pairs."""
    one, two = Kern(a["kerning"]), Kern(b["kerning"])
    lefts, rights = {}, {}
    for x, y in names.items():
        i, j = one.left.get(x), two.left.get(y)
        if i is not None or j is not None:
            lefts.setdefault((i, j), []).append(y)
        i, j = one.right.get(x), two.right.get(y)
        if i is not None or j is not None:
            rights.setdefault((i, j), []).append(y)
    found, pairs = [], 0
    for (li, lj), left in lefts.items():
        for (ri, rj), right in rights.items():
            was, now = one.cells.get((li, ri), 0) * k, two.cells.get((lj, rj), 0)
            if abs(was - now) >= 1:
                pairs += len(left) * len(right)
                found.append({"left": left, "right": right, "old": round(was), "new": now})
    # one line for the same change of one left group against several right ones
    lines = {}
    for f in found:
        lines.setdefault((tuple(f["left"]), f["old"], f["new"]), []).extend(f["right"])
    out = [{"left": list(l), "right": r, "old": o, "new": n} for (l, o, n), r in lines.items()]
    out.sort(key=lambda f: (-abs(f["new"] - f["old"]), -len(f["left"]) * len(f["right"]), f["left"][0]))
    return out, pairs


def _features(a, b, names):
    """{tag: {"gone": [[from, to]], "added": […]}} of substitutions, old glyph names as the new build calls them."""
    call = lambda text: " ".join(names.get(g, g) for g in text.split())
    out = {}
    for tag in sorted(a["substitutions"].keys() | b["substitutions"].keys()):
        was = {(call(x), call(y)) for x, y, _ in a["substitutions"].get(tag, [])}
        now = {(x, y) for x, y, _ in b["substitutions"].get(tag, [])}
        if was != now:
            out[tag] = {"gone": sorted(map(list, was - now)), "added": sorted(map(list, now - was))}
    return out


def _attached(data, call=lambda g: g):
    out = {}
    for marks, bases in data["marks"]:
        for base, (x, y) in bases.items():
            row = out.setdefault(call(base), {})
            for mark, (mx, my) in marks.items():
                row[call(mark)] = (x - mx, y - my)
    return out


def _marks(a, b, names, k):
    """[{"glyph", "marks": [names], "by": [dx, dy]}], glyphs that no longer take marks, glyphs that now do."""
    was, now = _attached(a, lambda g: names.get(g, g)), _attached(b)
    moved = []
    for base in was.keys() & now.keys():
        groups = {}
        for mark, (x, y) in now[base].items():
            if mark in was[base]:
                dx, dy = round(x - was[base][mark][0] * k), round(y - was[base][mark][1] * k)
                if (dx, dy) != (0, 0):
                    groups.setdefault((dx, dy), []).append(mark)
        moved += [{"glyph": base, "marks": sorted(m), "by": list(d)} for d, m in groups.items()]
    moved.sort(key=lambda m: (-math.hypot(*m["by"]), m["glyph"]))
    alive = set(names.values())
    return moved, sorted(g for g in was.keys() - now.keys() if g in alive), sorted(now.keys() - was.keys())


# ------------------------------------------------------------------ text

def _texts(a, b):
    """[{"lang", "name", "old", "new"}]: the length of a sentence per language, in thousandths of an em, where it changed."""
    out = []
    sides = []
    for d in (a, b):
        sides.append(({cp: n for n, g in d["glyphs"].items() for cp in g[0]}, d["glyphs"], Kern(d["kerning"]), d["metrics"]["upm"] or 1000))
    names = {x["tag"]: x["name"] for x in languages.database()["languages"]}
    for tag, text in SENTENCES.items():
        lengths = []
        for cmap, glyphs, kern, upm in sides:
            line = [cmap.get(ord(c)) for c in text]
            if None in line:
                break
            lengths.append((sum(glyphs[g][1] for g in line) + sum(kern(x, y) for x, y in zip(line, line[1:]))) * 1000 / upm)
        if len(lengths) == 2 and abs(lengths[0] - lengths[1]) >= 1:
            out.append({"lang": tag, "name": names.get(tag, tag), "old": round(lengths[0]), "new": round(lengths[1]),
                        "percent": round(100 * (lengths[1] - lengths[0]) / lengths[0], 2)})
    return sorted(out, key=lambda t: (-abs(t["percent"]), t["name"]))


def _coverage(cmap, features):
    cov = charsets.coverage(cmap)
    return ({n for n, c in cov.items() if c["have"] == c["total"]},
            {x["name"] for x in languages.coverage(cmap, compose="mark" in features)["supported"]})


# ------------------------------------------------------------------ one style

def _style(old, new, one, two, room, tick):
    kinds_a, kinds_b = old.styles[one], new.styles[two]
    kind = next((k for k in snapshot.KINDS if k in kinds_a and k in kinds_b), None)
    ka, kb = kind or next(iter(kinds_a)), kind or next(iter(kinds_b))
    out = {"label": two, "was": one if one != two else None}
    ra, rb = old.brief(one, ka), new.brief(two, kb)
    sha = lambda r: (r.get("source") or r)["sha256"]
    out["old"], out["new"] = {"path": ra["path"], "format": ra["format"]}, {"path": rb["path"], "format": rb["format"]}
    va, vb = old.view(one, ka), new.view(two, kb)
    upm = lambda r: r["metrics"]["upm"] or 1000
    known = snapshot.shared(va, vb) if va and vb and upm(ra) == upm(rb) else ({}, {})
    a = old.full(one, ka, lambda s: tick(s / 2), None, known[0])
    b = new.full(two, kb, lambda s: tick(0.5 + s / 2), (va, a) if va else None, known[1])
    whole = lambda side, name: snapshot.full((va, vb)[side], (a, b)[side], name)
    out["same_file"] = sha(ra) == sha(rb)
    k = (b["metrics"]["upm"] or 1000) / (a["metrics"]["upm"] or 1000)
    sources = "UFO" in (a["format"], b["format"])
    exact = k == 1 and a["kind"] == b["kind"] and (a["format"] == "UFO") == (b["format"] == "UFO")
    names, gone, added = match(a["glyphs"], b["glyphs"], whole)
    redrawn, widths = _glyphs(a, b, names, k, exact, sources, whole)
    back = {y: x for x, y in names.items()}
    first = lambda d, n: (d["glyphs"][n][0] or [None])[0]

    def at(view, place):
        return view.font.getGlyphSet(location=snapshot.ends(view.facts)[place]) if place else view.glyph_set
    sets = {}
    drawn = []
    for name, place in redrawn.items():
        item = {"glyph": name, "code": first(b, name), "at": place or None, "shift": None}
        if exact and va and vb:
            if place not in sets:
                sets[place] = (at(va, place), at(vb, place))
            item["shift"] = _shift(sets[place][0], back[name], sets[place][1], name)
        else:
            g, h = a["glyphs"][back[name]], b["glyphs"][name]
            if g[3] and h[3]:
                item["box"] = round(max(abs(x * k - y) for x, y in zip(g[3], h[3])))
        drawn.append(item)
    # a point moved by a unit is mostly rounding of another export: those stand apart
    rounding = [d for d in drawn if d["shift"] is not None and d["shift"] <= 1.5]
    drawn = [d for d in drawn if d["shift"] is None or d["shift"] > 1.5]
    letter = lambda c: bool(c) and unicodedata.category(chr(c))[0] == "L"
    size = lambda d: d["shift"] or d.get("box") or 0
    drawn.sort(key=lambda d: (not letter(d["code"]), d["shift"] is not None, -size(d), d["code"] or 1 << 30))  # letters first: what people look for
    changed_widths = {w[0]: w for w in widths}
    if va and vb:
        for d in drawn:
            if room <= 0:
                break
            room -= 1
            x, y, place = back[d["glyph"]], d["glyph"], d["at"] or ""
            if place not in sets:
                sets[place] = (at(va, place), at(vb, place))
            d["paths"] = [_path(sets[place][0], x), _path(sets[place][1], y)]
            d["widths"] = [round(sets[place][0][x].width * k), round(sets[place][1][y].width)]
            boxes = [[v * f for v in whole(side, n)[3] or (0, 0, 0, 0)] for side, n, f in ((0, x, k), (1, y, 1))]
            d["span"] = [round(min(0, *(q[0] for q in boxes))), round(max(*d["widths"], *(q[2] for q in boxes))), round(min(q[1] for q in boxes)), round(max(q[3] for q in boxes))]
    for v in (va, vb):
        if v:
            v.release()

    cmap_a, cmap_b = ({cp: n for n, g in d["glyphs"].items() for cp in g[0]} for d in (a, b))
    sets_a, langs_a = _coverage(cmap_a, a["features"])
    sets_b, langs_b = _coverage(cmap_b, b["features"])
    kern, pairs = _kerning(a, b, names, k)
    moved, lost, gained = _marks(a, b, names, k)
    subs = _features(a, b, names)
    table = lambda title, x, y: [[t, x.get(i), y.get(i)] for i, t in title.items() if x.get(i) != y.get(i)]
    out.update({
        "upm": [a["metrics"]["upm"], b["metrics"]["upm"]], "scale": k, "exact": exact, "vertical": [b["metrics"]["hhea"][0], b["metrics"]["hhea"][1]],
        "glyphs": {"old": len(a["glyphs"]), "new": len(b["glyphs"]),
                   "added": [[n, first(b, n)] for n in added], "gone": [[n, first(a, n)] for n in gone],
                   "renamed": [[x, y] for x, y in names.items() if x != y and not (GENERIC.match(x) or GENERIC.match(y))],
                   "redrawn": drawn, "rounding": [d["glyph"] for d in rounding], "widths": sorted(widths, key=lambda w: (-abs(w[2] - w[1]), w[0]))},
        "characters": {"added": sorted(cmap_b.keys() - cmap_a.keys()), "gone": sorted(cmap_a.keys() - cmap_b.keys())},
        "sets": {"added": sorted(sets_b - sets_a), "gone": sorted(sets_a - sets_b)},
        "languages": {"added": sorted(langs_b - langs_a), "gone": sorted(langs_a - langs_b)},
        "kerning": {"pairs": pairs, "groups": kern[:LISTED], "more": max(0, len(kern) - LISTED)},
        "features": {"added": sorted(set(b["features"]) - set(a["features"])), "gone": sorted(set(a["features"]) - set(b["features"])),
                     "rows": {t: {**{x: r[x][:LISTED] for x in r}, "counts": [len(r["gone"]), len(r["added"])]} for t, r in subs.items()}},
        "marks": {"moved": moved[:LISTED], "count": len(moved), "lost": lost, "gained": gained},
        "names": table(NAMES, a["names"], b["names"]) if not sources else table({"1": NAMES["1"], "2": NAMES["2"], "16": NAMES["16"], "17": NAMES["17"], "6": NAMES["6"]}, a["names"], b["names"]),
        "style": table(STYLE, a["style"], b["style"]) if not sources else [], "metrics": table(METRICS, a["metrics"], b["metrics"]),
        "axes": [a["axes"], b["axes"]] if a["axes"] != b["axes"] else None,
        "instances": {"added": _instances(b, a), "gone": _instances(a, b)},
        "ends_skipped": bool(a["ends_skipped"] or b["ends_skipped"]),
        "texts": _texts(a, b),
    })
    out["changed"] = any((drawn, widths, added, gone, kern, subs, moved, lost, gained, out["metrics"], out["axes"], out["instances"]["added"], out["instances"]["gone"],
                          out["features"]["added"], out["features"]["gone"], out["characters"]["added"], out["characters"]["gone"], out["glyphs"]["renamed"], out["style"],
                          [n for n in out["names"] if n[0] not in (NAMES["3"], NAMES["5"])]))
    out["warnings"] = _warnings(out, a, b, k, changed_widths)
    return out


def _instances(a, b):
    there = {i["name"] for i in b["instances"]}
    return [i["name"] for i in a["instances"] if i["name"] not in there]


def line_height(rec):
    """{"macOS", "Windows"}: height of a line in thousandths of an em, as Hosts read it from the metrics."""
    m, upm = rec["metrics"], rec["metrics"]["upm"] or 1000
    asc, desc, gap = m["hhea"]
    out = {"macOS and browsers on it": (asc - desc + gap) * 1000 / upm}
    typo = "USE_TYPO_METRICS" in (rec["style"].get("fs_selection") or []) and m.get("typo")
    if typo:
        out["Windows"] = (typo[0] - typo[1] + typo[2]) * 1000 / upm
    elif m.get("win"):
        out["Windows"] = sum(m["win"]) * 1000 / upm
    return out


def char(c):
    """A character as it can be shown in a line of text: a mark on a circle, what has no picture by its number."""
    ch = chr(c)
    return f"U+{c:04X}" if not ch.isprintable() or ch.isspace() else "\u25cc" + ch if unicodedata.category(ch)[0] == "M" else ch


def _chars(cps, n=24):
    cps = sorted(cps, key=lambda c: (unicodedata.category(chr(c)) in ("Co", "Cc", "Cf", "Zs"), c))  # what can be seen comes first
    shown = " ".join(map(char, cps[:n]))
    return shown + (f" … and {len(cps) - n} more" if len(cps) > n else "")


def _some(items, n=8):
    items = list(items)
    return ", ".join(map(str, items[:n])) + (f" … and {len(items) - n} more" if len(items) > n else "")


def _n(n, one, many=None):
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def _warnings(out, a, b, k, widths):
    """[(level, key, title, what happens, detail)] of one style."""
    w = []
    add = lambda *x: w.append(x)
    na, nb = a["names"], b["names"]
    sources = "UFO" in (a["format"], b["format"])
    if na.get("6") != nb.get("6"):
        add("breaks", "postscript", "The PostScript name changed", "InDesign, Illustrator and PDF find a font by this name: documents ask for the old one and report it missing.", f"{na.get('6')} → {nb.get('6')}")
    if (na.get("1"), na.get("2")) != (nb.get("1"), nb.get("2")):
        add("breaks", "family", "The family or style name in menus changed", "Word and other Office programs store this pair of names: text in the old font falls back to a substitute.",
            f"{na.get('1')} / {na.get('2')} → {nb.get('1')} / {nb.get('2')}")
    elif (na.get("16"), na.get("17")) != (nb.get("16"), nb.get("17")):
        add("breaks", "typographic", "The typographic family or style name changed", "Design programs group and find styles by these names (ID 16 and 17).",
            f"{na.get('16')} / {na.get('17')} → {nb.get('16')} / {nb.get('17')}")
    if out["characters"]["gone"]:
        gone = out["characters"]["gone"]
        add("breaks", "characters", "Characters are gone", "Text that has them is set in another font there, or shows an empty box.", f"{_n(len(gone), 'character')}: {_chars(gone)}")
    axes_a, axes_b = {x["tag"]: x for x in a["axes"]}, {x["tag"]: x for x in b["axes"]}
    lost = sorted(axes_a.keys() - axes_b.keys())
    if lost:
        add("breaks", "axes", "An axis is gone", "Styles set with it jump to the default of the font.", _some(lost))
    narrower = [t for t in axes_a.keys() & axes_b.keys() if axes_b[t]["min"] > axes_a[t]["min"] or axes_b[t]["max"] < axes_a[t]["max"]]
    if narrower:
        add("breaks", "range", "The range of an axis became smaller", "Values outside it are cut to the nearest end.",
            _some(f"{t} {axes_a[t]['min']:g}–{axes_a[t]['max']:g} → {axes_b[t]['min']:g}–{axes_b[t]['max']:g}" for t in sorted(narrower)))
    home = [t for t in axes_a.keys() & axes_b.keys() if axes_a[t]["default"] != axes_b[t]["default"]]
    if home:
        add("moves", "default", "The default of an axis changed", "Text that sets no value for the axis changes its look.",
            _some(f"{t} {axes_a[t]['default']:g} → {axes_b[t]['default']:g}" for t in sorted(home)))
    if out["instances"]["gone"]:
        add("breaks", "instances", "Named instances are gone", "Documents that use such a style report it missing.", _some(out["instances"]["gone"]))
    if out["features"]["gone"]:
        add("breaks", "features", "OpenType features are gone", "Text with them switched on goes back to the default forms.", _some(out["features"]["gone"]))
    fewer = {t: r["counts"][0] for t, r in out["features"]["rows"].items() if r["counts"][0] and t not in out["features"]["gone"]}
    if fewer:
        add("breaks", "substitutions", "Features replace some glyphs differently, or not any more", "Text with the feature on changes its look.", _some(f"{t} ({n})" for t, n in fewer.items()))
    if out["marks"]["lost"]:
        add("breaks", "marks", "Glyphs that no longer take combining marks", "An accent typed after them lands in the wrong place.", _some(out["marks"]["lost"]))
    ta, tb = a["style"].get("fs_type"), b["style"].get("fs_type")
    if not sources and ta != tb and STRICT.get((tb or 0) & 14, 0) > STRICT.get((ta or 0) & 14, 0):
        add("breaks", "embedding", "Embedding became stricter", "Programs may refuse to put the font into a PDF or a document.", f"{FS_TYPE.get((ta or 0) & 14, ta)} → {FS_TYPE.get((tb or 0) & 14, tb)}")

    coded = [x for x in widths.values() if b["glyphs"][x[0]][0]]
    if coded:
        add("moves", "widths", "Advance widths changed", "Lines break in other places and text may take more or fewer lines.",
            f"{_n(len(coded), 'character')}: " + _some(f"{g} {o:g} → {n:g}" + (f" at {p[0]}" if p else "") for g, o, n, *p in sorted(coded, key=lambda x: -abs(x[2] - x[1]))))
    if out["kerning"]["pairs"]:
        g = out["kerning"]["groups"][0]
        add("moves", "kerning", "Kerning changed", "Lines get a little longer or shorter; long text may break differently.",
            f"{_n(out['kerning']['pairs'], 'pair')}; the largest change: {g['left'][0]} {g['right'][0]} {g['old']} → {g['new']}")
    ha, hb = line_height(a), line_height(b)
    lines = [f"{where} {ha[where]:.0f} → {hb[where]:.0f}" for where in ha if where in hb and abs(ha[where] - hb[where]) >= 1]
    if lines and not sources:
        add("moves", "lines", "Line height changed", "Text with automatic line spacing takes another height; lines on a page and in buttons move.", _some(lines) + " (in 1/1000 em)")
    if k != 1:
        add("note", "upm", "Units per em changed", "The size of the letters stays if everything was scaled; values below are compared at the new scale.", f"{a['metrics']['upm']} → {b['metrics']['upm']}")
    if out["marks"]["moved"]:
        add("note", "marks_moved", "Combining marks sit elsewhere", "Accents that are put together of two characters look different.", f"on {_n(len({m['glyph'] for m in out['marks']['moved']}), 'glyph')}")
    if a["kind"] != b["kind"] and not sources:
        add("note", "outlines", "The kind of outlines changed", "With the old file still installed, two fonts of one name compete. Curves of another kind are compared by box and area only.", f"{a['format']} → {b['format']}")
    if not sources:
        ra, rb = a["style"].get("revision") or 0, b["style"].get("revision") or 0
        if rb < ra:
            add("note", "version", "The version number went down", "Installers and font managers keep the higher version and may refuse the new file.", f"{ra:.3f} → {rb:.3f}")
        elif rb == ra and out["changed"]:
            add("note", "version_same", "The version number is the same", "The font changed but says it did not: nobody can tell the two files apart, and caches keep the old one.", f"{ra:.3f}")
    return w


# ------------------------------------------------------------------ findings

def _findings(old, new, pairs):
    """Findings of the two inspections side by side; None when either side was not inspected."""
    if not old or not new:
        return None
    now_name = dict(pairs)
    call = lambda f: {now_name.get(s, s) for s in f["styles"]}
    left, out = list(old["list"]), {"new": [], "changed": [], "same": [], "fixed": []}
    rest = []
    for f in new["list"]:
        twin = next((o for o in left if o["check"] == f["check"] and o["summary"] == f["summary"]), None)
        if twin:
            left.remove(twin)
            out["same"].append(f)
        elif not f.get("settled"):  # what the project has settled is no news
            rest.append(f)
    for f in rest:
        twin = next((o for o in left if o["check"] == f["check"] and call(o) & set(f["styles"])), None)
        if twin:
            left.remove(twin)
            out["changed"].append({**f, "was": twin["summary"]})
        else:
            out["new"].append(f)
    out["fixed"] = left
    out["alike"] = (old["level"], old["core"], old["scope"]) == (new["level"], new["core"], new["scope"])
    out["ran"] = [{k: s[k] for k in ("level", "core", "scope")} for s in (old, new)]
    return out


# ------------------------------------------------------------------ all of it

def compare(old, new, today=None, progress=None, title=None):
    """The comparison of two Sides as one JSON object."""
    from . import VERSION
    if not old.styles or not new.styles:
        raise snapshot.SnapshotError(f"there is no readable font in the {'old' if not old.styles else 'new'} build")
    pairs, gone, added = pair(old, new)
    room, styles = max(12, DRAWN // max(1, len(pairs))), []
    for n, (one, two) in enumerate(pairs):
        tick = (lambda share: progress(n + share, len(pairs), two)) if progress else (lambda share: None)
        tick(0)
        styles.append(_style(old, new, one, two, room, tick))
    warnings = {}
    for s in styles:
        for level, key, head, text, detail in s.pop("warnings"):
            warnings.setdefault((level, key), {"level": level, "key": key, "title": head, "text": text, "styles": []})["styles"].append({"label": s["label"], "detail": detail})
    if gone:
        warnings["breaks", "styles"] = {"level": "breaks", "key": "styles", "title": "Styles are gone", "text": "Documents that use them report a missing font.",
                                        "styles": [{"label": g, "detail": ""} for g in gone]}
    order = list(LEVELS)
    result = {
        "schema": SCHEMA, "core": VERSION, "date": today or datetime.date.today().isoformat(),
        "title": title or _title(new),
        "old": {"files": old.files, "snapshot": bool(old.saved), "styles": len(old.styles)},
        "new": {"files": new.files, "snapshot": bool(new.saved), "styles": len(new.styles)},
        "warnings": sorted(warnings.values(), key=lambda w: (order.index(w["level"]), w["key"] != "styles")),
        "styles": styles, "gone": gone, "added": added,
        "findings": _findings(old.findings, new.findings, pairs),
        "drawings": not (old.saved or new.saved), "undrawn": sum("paths" not in d for s in styles for d in s["glyphs"]["redrawn"]) if not (old.saved or new.saved) else 0,
    }
    result["notes"] = release_notes(result)
    return result


def _title(side):
    names = [side.brief(n)["style"].get("family") or "?" for n in side.styles]
    families = sorted(set(names), key=lambda n: (-names.count(n), n))
    return families[0] if len(families) == 1 else f"{families[0]} and {_n(len(families) - 1, 'other family', 'other families')}"


def release_notes(r):
    """The changes in plain lines, to start release notes from."""
    lines = []

    def say(head, per_style):
        """One line for the styles that say the same."""
        groups = {}
        for label, text in per_style:
            if text:
                groups.setdefault(text, []).append(label)
        if len(groups) > 4 and all(re.search(r"^[\d,]+ \w+$", t) for t in groups):  # numbers that differ from style to style
            n = sorted(int(t.split()[0].replace(",", "")) for t in groups)
            lines.append(f"- {head}{n[0]:,} to {n[-1]:,} {next(t for t in groups if not t.startswith('1 ')).split()[1]} a style, in {_n(sum(map(len, groups.values())), 'style')}")
            return
        for text, labels in groups.items():
            where = "" if len(labels) == len(r["styles"]) else f" ({_some(labels, 4)})"
            lines.append(f"- {head}{text}{where}")
    each = lambda fn: [(s["label"], fn(s)) for s in r["styles"]]
    if r["added"]:
        lines.append(f"- New styles: {_some(r['added'], 30)}")
    if r["gone"]:
        lines.append(f"- Removed styles: {_some(r['gone'], 30)}")
    say("Added ", each(lambda s: s["characters"]["added"] and f"{_n(len(s['characters']['added']), 'character')}: {_chars(s['characters']['added'], 60)}"))
    say("Removed ", each(lambda s: s["characters"]["gone"] and f"{_n(len(s['characters']['gone']), 'character')}: {_chars(s['characters']['gone'], 60)}"))
    say("New languages: ", each(lambda s: s["languages"]["added"] and _some(s["languages"]["added"], 30)))
    say("Complete character sets: ", each(lambda s: s["sets"]["added"] and _some(s["sets"]["added"], 30)))
    say("New OpenType features: ", each(lambda s: s["features"]["added"] and _some(s["features"]["added"], 30)))
    say("Removed OpenType features: ", each(lambda s: s["features"]["gone"] and _some(s["features"]["gone"], 30)))
    say("Redrawn: ", each(lambda s: s["glyphs"]["redrawn"] and f"{_n(len(s['glyphs']['redrawn']), 'glyph')}: {_some((_sign(d) for d in s['glyphs']['redrawn']), 40)}"))
    say("Changed widths: ", each(lambda s: s["glyphs"]["widths"] and _n(len(s["glyphs"]["widths"]), "glyph")))
    say("Changed kerning: ", each(lambda s: s["kerning"]["pairs"] and _n(s["kerning"]["pairs"], "pair")))
    say("", each(lambda s: any(m[0].startswith(("hhea", "typo", "win")) for m in s["metrics"]) and "Changed line spacing metrics"))
    lines += [f"- Fixed: {f['title']}: {f['summary']} ({_some(f['styles'], 4)})" for f in (r["findings"] or {}).get("fixed", [])[:20]]
    return "\n".join(x.rstrip() for x in lines) or "- No changes in what the font contains"


def _sign(d):
    return char(d["code"]) if d["code"] and not char(d["code"]).startswith("U+") else d["glyph"]
