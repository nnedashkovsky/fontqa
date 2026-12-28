"""Font sources: UFO 2 and 3, alone or as the masters of a designspace.

A source is not a font: it has no tables, its marks are anchors, its kerning is a list of pairs and groups. Most
questions of this tool are asked of a font. So a source is compiled in memory into a scratch font, the way a font
compiler would do it: outlines, character map, metrics, features.fea, kerning, mark and mkmk from the anchors. The
checks of the drawing, the test page and the glyph view then work on it as they do on a finished font. Checks of the
container, the names and the tables do not run on it: those values are the compiler's, not the designer's.

What only a source can tell (a component without its base, a kerning group with a glyph that is not there, a point off
the grid, masters that do not match) is found while reading it, and travels in the scratch font as a private table,
FQAs. So a prepared source is one file of bytes, like a font: the page and the terminal pass it on unchanged, the facts
are cached by its hash, and both report the same.

The files of the source are only read. No library beyond fontTools: the page has nothing else to install.
"""

import atexit
import hashlib
import io
import json
import os
import plistlib
import posixpath
import re
import shutil
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict

from fontTools import unicodedata as ucd
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.pointPen import PointToSegmentPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import newTable

TABLE = "FQAs"                 # the private table with what the source says
BROKEN = b"FQA!"               # a source that could not be read: these bytes, then JSON with the reason
ZIP = b"PK\x03\x04"
MAX_UNPACKED = 2 << 30         # an archive that unpacks to more than this is refused
KEEP_POINTS = 40               # glyphs whose exact points travel with the source, for the pictures


class SourceError(ValueError):
    """A sentence for the person who dropped the source."""


# ------------------------------------------------------------------ finding sources among files

def is_ufo(name):
    return name.lower().endswith(".ufo")


def unpack(path, rel, into):
    """An archive next to nothing: its files under `into`/<archive name>. Returns [(absolute, relative)] of its top entries.

    Safari hands a dropped .ufo package over as a zip that is still called .ufo, and .ufoz is a zip by definition: an
    archive is known by its first bytes, not by its name.
    """
    stem = re.sub(r"\.(zip|ufoz)$", "", os.path.basename(rel), flags=re.I)
    try:
        archive = zipfile.ZipFile(path)
        entries = [i for i in archive.infolist() if not i.is_dir()]
        if sum(i.file_size for i in entries) > MAX_UNPACKED:
            raise SourceError("the archive unpacks to more than 2 GB")
        files = {}
        for info in entries:
            parts = info.filename.replace("\\", "/").split("/")
            if ".." in parts or parts[0] == "__MACOSX" or any(p.startswith(".") for p in parts):
                continue
            files["/".join(p for p in parts if p)] = info
        roots = {n.split("/")[0] for n in files}
        if "metainfo.plist" in files:                          # the package itself, without its folder
            base = [stem if is_ufo(stem) else stem + ".ufo"]
        elif len(roots) == 1 and not any(n in roots for n in files):
            base = []                                          # one folder inside: its own name is enough
        else:
            base = [stem]
        home = tempfile.mkdtemp(dir=into)
        for name, info in files.items():
            full = os.path.join(home, *base, *name.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as fh:
                fh.write(archive.read(info))
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError) as exc:
        raise SourceError(f"the archive cannot be opened ({exc})") from exc
    return [(os.path.join(home, n), n) for n in sorted(os.listdir(home))]


def is_zip(path):
    if not os.path.isfile(path):
        return False
    with open(path, "rb") as fh:
        return fh.read(4) == ZIP


_SCRATCH = []


def _scratch_folder():
    """A folder for scratch fonts, removed when the program ends."""
    if not _SCRATCH or not os.path.isdir(_SCRATCH[0]):
        folder = tempfile.mkdtemp(prefix="fontqa-")
        _SCRATCH[:] = [folder]
        atexit.register(shutil.rmtree, folder, ignore_errors=True)
    return _SCRATCH[0]


def forget():
    """Delete the scratch fonts and unpacked archives: the page keeps their bytes itself."""
    shutil.rmtree(_scratch_folder(), ignore_errors=True)


def prepare(ufos, designspaces=(), broken=(), progress=None):
    """Compile sources. `ufos` and `designspaces` are [(absolute, relative)], `broken` [(relative, reason)].

    Returns [(absolute path of the scratch file, relative path of the source)], sorted. The masters a designspace names are
    read even when they were not given themselves; what a designspace says about them is kept with its default master.
    """
    ufos = {rel: path for path, rel in ufos}
    projects = []
    for path, rel in designspaces:
        project = _designspace(path, rel, ufos)
        for m in project["masters"]:
            if m["path"] is not None and m["path"] not in ufos and os.path.isdir(m["abs"]):
                ufos[m["path"]] = m["abs"]
        projects.append(project)
    out, sources, failed = {}, {}, dict(broken)
    order = sorted(ufos)
    for n, rel in enumerate(order):
        if progress:
            progress(n, len(order), rel)
        try:
            sources[rel] = Ufo(ufos[rel])
        except SourceError as exc:
            failed[rel] = str(exc)
    for project in projects:
        _compare_masters(project, sources)
        home = project.pop("home")
        if home:
            sources[home].designspaces.append(project)
        else:
            failed[project["path"]] = project["error"] or "none of its masters could be read: give the whole folder, the .ufo files with the .designspace"
    for rel in list(sources):
        try:
            out[rel] = sources.pop(rel).scratch()
        except Exception as exc:  # a source that cannot be compiled is a finding, not a crash
            failed[rel] = f"it cannot be compiled ({type(exc).__name__}: {exc})"[:300]
    for rel, reason in failed.items():
        out[rel] = BROKEN + json.dumps({"error": reason}, ensure_ascii=False).encode("utf-8")
    folder = tempfile.mkdtemp(dir=_scratch_folder())
    written = []
    for n, rel in enumerate(sorted(out)):
        full = os.path.join(folder, f"{n:04d}")
        with open(full, "wb") as fh:
            fh.write(out[rel])
        written.append((full, rel))
    return written


def error_of(data):
    """The reason a source could not be read, from its bytes."""
    return json.loads(data[len(BROKEN):].decode("utf-8")).get("error") or "it cannot be read"


# ------------------------------------------------------------------ reading a UFO

def _number(text, default=0.0):
    try:
        return float(text)
    except (TypeError, ValueError):
        return default


def parse_glif(data):
    """One .glif: width, code points, contours of (x, y, type, name), components, anchors."""
    root = ET.fromstring(data)
    g = {"width": 0.0, "unicodes": [], "contours": [], "components": [], "anchors": []}
    for el in root:
        if el.tag == "advance":
            g["width"] = _number(el.get("width"))
        elif el.tag == "unicode":
            try:
                g["unicodes"].append(int(el.get("hex"), 16))
            except (TypeError, ValueError):
                pass
        elif el.tag == "anchor":
            g["anchors"].append((el.get("name") or "", _number(el.get("x")), _number(el.get("y"))))
        elif el.tag == "outline":
            for c in el:
                if c.tag == "contour":
                    pts = [(_number(p.get("x")), _number(p.get("y")), None if p.get("type") in (None, "offcurve") else p.get("type"), p.get("name"))
                           for p in c if p.tag == "point"]
                    if len(pts) == 1 and pts[0][2] == "move":
                        if pts[0][3]:  # UFO 2 keeps an anchor as a contour of one named point
                            g["anchors"].append((pts[0][3], pts[0][0], pts[0][1]))
                    elif pts:
                        g["contours"].append(pts)
                elif c.tag == "component" and c.get("base"):
                    g["components"].append((c.get("base"), tuple(_number(c.get(k), d) for k, d in (
                        ("xScale", 1.0), ("xyScale", 0.0), ("yxScale", 0.0), ("yScale", 1.0), ("xOffset", 0.0), ("yOffset", 0.0)))))
    return g


class _Drawn:
    """A glyph of the source as fontTools pens expect it."""

    def __init__(self, g):
        self.g, self.width = g, g["width"]

    def draw(self, pen):
        to = PointToSegmentPen(pen)
        for contour in self.g["contours"]:
            to.beginPath()
            for x, y, kind, _ in contour:
                to.addPoint((x, y), segmentType=kind)
            to.endPath()
        for base, transformation in self.g["components"]:
            pen.addComponent(base, transformation)


# names feaLib accepts after a backslash; a glyph with another name takes no part in kerning and marks
_FEA_NAME = re.compile(r"^[A-Za-z_.][A-Za-z0-9_.+*:^~!/\-]*$")
_LETTERS = re.compile(r"\W")


class Ufo:
    def __init__(self, folder):
        self.folder = folder
        self.designspaces = []
        self.problems = {"missing": [], "broken": [], "orphans": [], "loops": [], "bases": {}}
        digest, self.size, self.count = hashlib.sha256(), 0, 0
        for root, dirs, files in os.walk(folder):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for fn in sorted(files):
                if fn.startswith("."):
                    continue
                full = os.path.join(root, fn)
                with open(full, "rb") as fh:
                    data = fh.read()
                digest.update(os.path.relpath(full, folder).replace(os.sep, "/").encode("utf-8") + b"\0" + hashlib.sha256(data).digest())
                self.size += len(data)
                self.count += 1
        self.sha256 = digest.hexdigest()
        meta = self.plist("metainfo.plist")
        if not isinstance(meta, dict):
            raise SourceError("it is not a UFO: metainfo.plist is missing")
        self.version = int(_number(meta.get("formatVersion")))
        if self.version not in (2, 3):
            raise SourceError(f"UFO {meta.get('formatVersion')} is not supported: open it in a font editor and save it as UFO 3")
        self.creator = str(meta.get("creator") or "")
        self.info = self.plist("fontinfo.plist") or {}
        self.lib = self.plist("lib.plist") or {}
        self.groups = {k: [n for n in v if isinstance(n, str)] for k, v in (self.plist("groups.plist") or {}).items() if isinstance(v, list)}
        self.kerning = {a: {b: v for b, v in seconds.items() if isinstance(v, (int, float))}
                        for a, seconds in (self.plist("kerning.plist") or {}).items() if isinstance(seconds, dict)}
        layers = self.plist("layercontents.plist") or [["public.default", "glyphs"]]
        self.layers = {name: d for name, d in layers}
        directory = self.layers.get("public.default") or ("glyphs" if "glyphs" in self.layers.values() else layers[0][1])
        contents = self.plist(directory + "/contents.plist")
        if not contents:
            raise SourceError(f"it has no glyphs: {directory}/contents.plist is missing or empty. If it was just exported or copied, the copy is not complete")
        self.glyphs = {}
        for name, fn in contents.items():
            g = self._glif(directory, name, fn)
            if g is not None:
                self.glyphs[name] = g
        there = os.path.join(folder, *directory.split("/"))
        used = {fn.lower() for fn in contents.values()}
        self.problems["orphans"] = sorted(fn for fn in os.listdir(there) if fn.lower().endswith(".glif") and not fn.startswith(".") and fn.lower() not in used)
        listed = [n for n in self.lib.get("public.glyphOrder") or [] if n in self.glyphs]
        listed = list(dict.fromkeys(listed))
        self.order = listed + sorted(set(self.glyphs) - set(listed))
        self.skip = {n for n in self.lib.get("public.skipExportGlyphs") or [] if n in self.glyphs}
        kinds = Counter(p[2] for g in self.glyphs.values() for c in g["contours"] for p in c if p[2] in ("curve", "qcurve"))
        self.quadratic = kinds["qcurve"] > kinds["curve"]
        self.curves = "quadratic" if self.quadratic else "cubic" if kinds else "straight lines only"
        self._check_components()

    def _glif(self, directory, name, fn):
        path = os.path.join(self.folder, *directory.split("/"), fn)
        if not os.path.isfile(path):
            self.problems["missing"].append(name)
            return None
        try:
            with open(path, "rb") as fh:
                return parse_glif(fh.read())
        except ET.ParseError as exc:
            self.problems["broken"].append([name, str(exc)])
            return None

    def plist(self, path):
        full = os.path.join(self.folder, *path.split("/"))
        if not os.path.isfile(full):
            return None
        try:
            with open(full, "rb") as fh:
                return plistlib.load(fh)
        except Exception as exc:
            raise SourceError(f"{path} is damaged ({type(exc).__name__}: {exc})"[:200]) from exc

    def layer(self, name):
        """Glyphs of another layer: a designspace may keep a master there."""
        directory = self.layers.get(name)
        contents = self.plist(directory + "/contents.plist") if directory else None
        if contents is None:
            return None
        return {n: g for n, g in ((n, self._glif(directory, n, fn)) for n, fn in contents.items()) if g is not None}

    def _check_components(self):
        """Components without a base, and glyphs that end up inside themselves: both are left out of the scratch font."""
        for name in self.order:
            g = self.glyphs[name]
            gone = [b for b, _ in g["components"] if b not in self.glyphs]
            if gone:
                self.problems["bases"][name] = sorted(set(gone))
                g["components"] = [c for c in g["components"] if c[0] in self.glyphs]
        state = {}
        for start in self.order:
            stack = [(start, iter([b for b, _ in self.glyphs[start]["components"]]))]
            if start in state:
                continue
            state[start] = 1
            while stack:
                name, bases = stack[-1]
                base = next(bases, None)
                if base is None:
                    state[name] = 2
                    stack.pop()
                elif base not in state:
                    state[base] = 1
                    stack.append((base, iter([b for b, _ in self.glyphs[base]["components"]])))
                elif state[base] == 1:
                    self.problems["loops"].append(name)
                    self.glyphs[name]["components"] = [c for c in self.glyphs[name]["components"] if c[0] != base]

    # -------------------------------------------------------------- features
    def features(self):
        """(text of features.fea with its includes put in, [(file, line)] of every line). A compiler looks for an included
        file beside the .ufo, some editors inside it: both are tried."""
        out, origin = [], []

        def add(path, shown, depth):
            with open(path, "rb") as fh:
                text = fh.read().decode("utf-8", "replace")
            for n, line in enumerate(text.splitlines(), 1):
                m = re.match(r"^\s*include\s*\(([^)]*)\)\s*;?\s*(#.*)?$", line)
                if not m:
                    out.append(line)
                    origin.append((shown, n))
                    continue
                wanted = m.group(1).strip()
                places = [os.path.join(d, *wanted.split("/")) for d in (os.path.dirname(self.folder), self.folder, os.path.dirname(path))]
                # a text the source points at: a .fea file, or anything in the folder the source lies in
                near = os.path.realpath(os.path.dirname(self.folder)) + os.sep
                found = next((p for p in places if os.path.isfile(p) and (p.lower().endswith(".fea") or os.path.realpath(p).startswith(near))), None)
                if found is None or depth > 20:
                    raise SourceError(f"{shown}, line {n}: the included file {wanted} is not there; give the whole folder, not the .ufo alone")
                add(found, posixpath.basename(wanted), depth + 1)

        main = os.path.join(self.folder, "features.fea")
        if os.path.isfile(main):
            add(main, "features.fea", 0)
        return "\n".join(out), origin

    def categories(self):
        """(marks, a test whether a glyph takes marks), as ufo2ft decides: the listed categories, else the anchors."""
        cats = self.lib.get("public.openTypeCategories") or {}
        if cats:
            return {n for n in self.order if cats.get(n) == "mark"}, lambda n: cats.get(n) == "base"
        return {n for n in self.order if any(a[0].startswith("_") for a in self.glyphs[n]["anchors"])}, lambda n: True

    def _mark_fea(self, order, skip):
        """mark, mkmk and the glyph classes from the anchors."""
        ok = [n for n in order if n in self.glyphs and _FEA_NAME.match(n)]
        marks, takes = self.categories()
        classes = defaultdict(list)
        for n in ok:
            if n in marks:
                for name, x, y in self.glyphs[n]["anchors"]:
                    if name.startswith("_") and len(name) > 1:
                        classes[name[1:]].append((n, x, y))
        ids = {k: f"@FQA_{i}_{_LETTERS.sub('_', k)}" for i, k in enumerate(sorted(classes))}
        lines = [f"markClass \\{n} <anchor {round(x)} {round(y)}> {ids[k]};" for k in sorted(classes) for n, x, y in dict((m[0], m) for m in classes[k]).values()]
        # one lookup for each kind of anchor: a mark may have several, and one lookup takes a mark in one class only
        base, mkmk = defaultdict(list), defaultdict(list)
        for n in ok:
            if n not in marks and not takes(n):
                continue
            for k, (x, y) in sorted(dict((name, (x, y)) for name, x, y in self.glyphs[n]["anchors"] if name in classes).items()):
                kind, rules = ("mark", mkmk) if n in marks else ("base", base)
                rules[k].append(f"    pos {kind} \\{n} <anchor {round(x)} {round(y)}> mark {ids[k]};")
        for tag, rules in (("mark", base), ("mkmk", mkmk)):
            if rules and tag not in skip:
                lines.append(f"feature {tag} {{")
                for i, k in enumerate(sorted(rules)):
                    lines += [f"  lookup fqa_{tag}_{i} {{", *rules[k], f"  }} fqa_{tag}_{i};"]
                lines.append(f"}} {tag};")
        bases = " ".join("\\" + n for n in ok if n not in marks and n != ".notdef")
        gdef = "" if "GDEF" in skip or not marks else (
            f"table GDEF {{\n  GlyphClassDef [{bases}], , [{' '.join(chr(92) + n for n in ok if n in marks)}], ;\n}} GDEF;")
        return lines, gdef

    def _direction(self, name):
        """True for a glyph of a right-to-left script, by its character or that of the glyph it is an alternate of."""
        g = self.glyphs.get(name)
        cps = g["unicodes"] if g else []
        if not cps and "." in name[1:]:
            cps = (self.glyphs.get(name[0] + name[1:].split(".")[0]) or {"unicodes": []})["unicodes"]
        return any(unicodedata.bidirectional(chr(cp)) in ("R", "AL") for cp in cps)

    def _kern_fea(self, order):
        """The kerning as pair positioning. The most exact pair goes first, as the UFO specification orders them."""
        ok = {n for n in order if n in self.glyphs and _FEA_NAME.match(n)}
        marks = self.categories()[0]
        ids, lines = {}, []

        def side(name, part):
            """(how the rule names this side, its glyphs): all of them, those that are marks, or those that are not."""
            members = [n for n in dict.fromkeys(self.groups.get(name) or [name]) if n in ok and (part is None or (n in marks) == part)]
            if name not in self.groups:
                return "\\" + name, members
            key = (name, tuple(members))
            if members and key not in ids:
                ids[key] = f"@FQK_{len(ids)}"
                lines.append(f"{ids[key]} = [{' '.join(chr(92) + n for n in members)}];")
            return ids.get(key), members

        # letters are kerned past the marks between them; pairs with a mark in them need a lookup that sees marks
        rules = {(rtl, seen): [[], [], [], []] for seen in (False, True) for rtl in (False, True)}
        for a in sorted(self.kerning):
            for b in sorted(self.kerning[a]):
                value = round(self.kerning[a][b])
                wide = (a in self.groups) * 2 + (b in self.groups)
                for seen, one, two in ((False, False, False), (True, None, True), (True, True, False)):
                    (left, first), (right, second) = side(a, one), side(b, two)
                    if not first or not second:
                        continue
                    rtl = any(map(self._direction, first)) or any(map(self._direction, second))
                    amount = f"<{value} 0 {value} 0>" if rtl else str(value)
                    rules[rtl, seen][wide].append(f"    {'enum ' if wide in (1, 2) else ''}pos {left} {right} {amount};")
        body = []
        for (rtl, seen), parts in rules.items():
            found = [r for part in parts for r in part]
            if found:
                name = "fqa_kern" + ("_rtl" if rtl else "") + ("_marks" if seen else "")
                flags = " ".join((["RightToLeft"] if rtl else []) + ([] if seen else ["IgnoreMarks"]))
                body += [f"  lookup {name} {{", f"    lookupflag {flags or 0};", *found, f"  }} {name};"]
        return lines + ["feature kern {", *body, "} kern;"] if body else []

    def _systems(self):
        """languagesystem statements for a features.fea that has none: a compiler registers the scripts of the characters."""
        tags = []
        found = Counter(ucd.script(chr(cp)) for g in self.glyphs.values() for cp in g["unicodes"])
        for code in sorted(found):
            if code not in ("Zyyy", "Zinh", "Zzzz"):
                tags += [t for t in ucd.ot_tags_from_script(code) if t != "DFLT" and t not in tags]
        return "\n".join(["languagesystem DFLT dflt;"] + [f"languagesystem {t} dflt;" for t in tags])

    # -------------------------------------------------------------- the scratch font
    def scratch(self):
        """The bytes of the scratch font: TrueType for a quadratic source, CFF for a cubic one, components drawn out."""
        drawn = {n: _Drawn(g) for n, g in self.glyphs.items()}
        order = [".notdef"] + [n for n in self.order if n != ".notdef" and n not in self.skip]
        upm = _number(self.info.get("unitsPerEm"), 1000.0)
        upm = int(upm) if 16 <= upm <= 16384 else 1000
        cmap, outlines, metrics, tops = {}, {}, {}, []
        for n in order:
            pen = TTGlyphPen(None) if self.quadratic else None
            if n in drawn:
                rec = DecomposingRecordingPen(drawn)
                drawn[n].draw(rec)
                for cp in self.glyphs[n]["unicodes"]:
                    if 0 <= cp <= 0x10FFFF:
                        cmap.setdefault(cp, n)
                width = max(0, round(drawn[n].width))
            else:  # a compiler draws a box for a source without .notdef
                rec, width = DecomposingRecordingPen({}), upm // 2
                e = upm // 20
                box = [(e, 0), (width - e, 0), (width - e, upm * 7 // 10), (e, upm * 7 // 10)]
                rec.moveTo(box[0])
                for p in (box if not self.quadratic else [box[0]] + box[:0:-1])[1:]:
                    rec.lineTo(p)
                rec.closePath()
            if self.quadratic:
                rec.replay(Cu2QuPen(pen, 1.0, reverse_direction=False))
                outlines[n] = pen.glyph()
            else:
                # not specialised and not rounded: the points stay where the source has them
                pen = T2CharStringPen(width, None, roundTolerance=0)
                rec.replay(pen)
                outlines[n] = pen.getCharString(optimize=False)
            bounds = BoundsPen(None)
            rec.replay(bounds)
            metrics[n] = (width, round(bounds.bounds[0]) if bounds.bounds else 0)
            if bounds.bounds:
                tops.append((bounds.bounds[1], bounds.bounds[3]))
        text = lambda key, other="": str(self.info.get(key) or other).strip()
        family = text("openTypeNamePreferredFamilyName") or text("familyName") or "Untitled"
        style = text("openTypeNamePreferredSubfamilyName") or text("styleName") or "Regular"
        ps = re.sub(r"[^!-~]|[\[\](){}<>/%]", "", text("postscriptFontName") or f"{family}-{style}")[:63] or "Untitled"
        number = lambda key, other: max(-32768, min(32767, round(_number(self.info.get(key), other))))
        asc, desc = number("ascender", upm * 0.8), number("descender", -upm * 0.2)
        fb = FontBuilder(upm, isTTF=self.quadratic)
        fb.setupGlyphOrder(order)
        fb.setupCharacterMap(cmap)
        if self.quadratic:
            fb.setupGlyf(outlines)
        else:
            fb.setupCFF(ps, {"FullName": f"{family} {style}".encode("latin-1", "replace").decode("latin-1")}, outlines, {})
        fb.setupHorizontalMetrics(metrics)
        fb.setupHorizontalHeader(ascent=number("openTypeHheaAscender", asc), descent=number("openTypeHheaDescender", desc),
                                 lineGap=number("openTypeHheaLineGap", 0))
        fb.setupNameTable({"familyName": family, "styleName": style, "uniqueFontIdentifier": ps, "fullName": f"{family} {style}", "psName": ps,
                           "version": f"Version {number('versionMajor', 0)}.{number('versionMinor', 0):03d}"}, mac=False)
        slant = _number(self.info.get("italicAngle"))
        italic = bool(slant) or "italic" in text("styleMapStyleName").lower() or bool(re.search(r"italic|oblique", style, re.I))

        def top(char, key, usual):
            """x-height or cap height: what the source states, else what is drawn, so that a missing value is one finding, not two."""
            if self.info.get(key) is not None:
                return number(key, 0)
            pen = BoundsPen(drawn)
            drawn[cmap[ord(char)]].draw(pen) if ord(char) in cmap else None
            return round(pen.bounds[3]) if pen.bounds else round(upm * usual)

        fb.font["head"].macStyle = 2 if italic else 0
        fb.font["head"].created = fb.font["head"].modified = 3600000000  # the same source gives the same bytes, any day
        fb.font.recalcTimestamp = False
        fb.setupOS2(sTypoAscender=number("openTypeOS2TypoAscender", asc), sTypoDescender=number("openTypeOS2TypoDescender", desc),
                    sTypoLineGap=number("openTypeOS2TypoLineGap", 0),
                    usWinAscent=max(0, number("openTypeOS2WinAscent", max([asc] + [t[1] for t in tops]))),
                    usWinDescent=max(0, number("openTypeOS2WinDescent", -min([desc] + [t[0] for t in tops]))),
                    sxHeight=top("x", "xHeight", 0.5), sCapHeight=top("H", "capHeight", 0.7),
                    usWeightClass=max(1, min(1000, number("openTypeOS2WeightClass", 400))), usWidthClass=max(1, min(9, number("openTypeOS2WidthClass", 5))),
                    fsSelection=1 if italic else 0x40)
        fb.setupPost(italicAngle=slant, isFixedPitch=bool(self.info.get("postscriptIsFixedPitch")), underlinePosition=number("postscriptUnderlinePosition", -upm * 0.075),
                     underlineThickness=number("postscriptUnderlineThickness", upm * 0.05))
        fb.setupMaxp()
        features = self._compile_features(fb.font, order)
        table = newTable(TABLE)
        table.data = json.dumps(self.facts(features), ensure_ascii=False, sort_keys=True).encode("utf-8")
        fb.font[TABLE] = table
        out = io.BytesIO()
        fb.font.save(out)
        return out.getvalue()

    def _compile_features(self, font, order):
        """features.fea, kerning and marks into GSUB, GPOS, GDEF. What does not compile is reported, and the rest is built without it."""
        out = {"own": False, "error": None, "made": None}
        try:
            own, origin = self.features()
        except SourceError as exc:
            own, origin = "", []
            out["error"] = {"where": "", "text": str(exc), "glyphs": []}
        code = re.sub(r"#.*", "", own)
        out["own"] = bool(code.strip()) or bool(out["error"])
        # a feature the designer wrote is not written a second time, unless the text asks for it (ufo2ft's marker)
        skip = {t for t in ("kern", "mark", "mkmk") if re.search(rf"\bfeature\s+{t}\b[^{{]*{{", code) and not re.search(r"#\s*Automatic Code", own)}
        if re.search(r"\btable\s+GDEF\b", code):
            skip.add("GDEF")
        systems = "" if re.search(r"\blanguagesystem\b", code) else self._systems()

        def generated(skip):
            marks, gdef = self._mark_fea(order, skip)
            return "\n".join(([] if "kern" in skip else self._kern_fea(order)) + marks + [gdef]) + "\n"

        # when the designer's text is left out, its kern and mark are gone too, and all of ours is needed
        fallback = lambda: built(self._systems() + "\n" + generated(()))
        # languagesystem statements must come first; they share a line with the source, so its line numbers stay
        own = systems.replace("\n", " ") + " " + own

        def built(text):
            try:
                addOpenTypeFeaturesFromString(font, text)
                return None
            except Exception as exc:
                for tag in ("GSUB", "GPOS", "GDEF", "BASE", "STAT"):
                    if tag in font:
                        del font[tag]
                return exc

        if out["error"]:  # an include is not there: the designer's text is not complete, only ours is built
            fallback()
            return out
        both = built(own + "\n" + generated(skip))
        if both is None:
            return out
        alone = built(own) if code.strip() else None
        if alone is not None:
            out["error"] = self._where(alone, origin)
            fallback()
        else:
            out["made"] = _first_line(both)
        return out

    def _where(self, exc, origin):
        """{where: 'features.fea, line 12', text: what is wrong, glyphs: names that are not in the font} from a feaLib error."""
        text = " ".join(str(exc).split())
        place = lambda n: "{}, line {}".format(*origin[int(n) - 1]) if int(n) <= len(origin) else ""
        gone = re.findall(r"(\S+) \(first found at [^\s)]*?:(\d+):\d+\)", text)
        if gone:
            return {"where": place(gone[0][1]), "text": "it names glyphs that are not in the source", "glyphs": [g for g, _ in gone]}
        m = re.match(r"^(?:<features>|[^\s:]*):(\d+):\d+:\s*(.*)", text)
        where, text = (place(m.group(1)), m.group(2)) if m else ("", text)
        lost = re.search(r"Unknown glyph class @(\S+)", text)
        if lost and any(g.lstrip("@") == lost.group(1) for g in self.groups):
            text += ": it is a group in groups.plist, and compilers do not read classes from there"
        return {"where": where, "text": text[:300] or type(exc).__name__, "glyphs": []}

    # -------------------------------------------------------------- what only the source can tell
    def facts(self, features):
        exported = [n for n in self.order if n not in self.skip]
        composites = [n for n in exported if self.glyphs[n]["components"] and not self.glyphs[n]["contours"]]
        return {
            "kind": f"UFO {self.version}", "creator": self.creator, "curves": self.curves, "size": self.size, "files": self.count, "sha256": self.sha256,
            "glyphs": len(self.glyphs), "not_exported": sorted(self.skip), "kern_pairs": sum(map(len, self.kerning.values())), "groups": len(self.groups),
            "layers": len(self.layers), "composites": composites,
            "bases": sorted({b for g in self.glyphs.values() for b, _ in g["components"]}),
            "features": features, "info": self._info(), "problems": self.problems, "unicodes": self._unicodes(exported), "fractional": self._fractional(exported),
            "open": self._open(exported), "anchors": self._anchors(exported), "kerning": self._kerning(),
            "anchor_count": sum(len(self.glyphs[n]["anchors"]) for n in exported), "component_count": sum(len(self.glyphs[n]["components"]) for n in exported),
            "designspaces": self.designspaces,
        }

    def _info(self):
        """What a compiler takes from fontinfo.plist and cannot work out itself, and values that contradict each other."""
        i = self.info
        missing = [k for k in ("familyName", "styleName", "unitsPerEm", "ascender", "descender", "xHeight", "capHeight") if i.get(k) in (None, "")]
        wrong = []
        upm = i.get("unitsPerEm")
        if isinstance(upm, (int, float)) and (upm != int(upm) or not 16 <= upm <= 16384):
            wrong.append(["unitsPerEm", f"{upm:g}", "a whole number from 16 to 16384"])
        for k in ("ascender", "descender", "xHeight", "capHeight"):
            if isinstance(i.get(k), (int, float)) and abs(i[k]) > 32767:
                wrong.append([k, f"{i[k]:.0f}", "a value in font units"])
        ps = i.get("postscriptFontName")
        if ps and (len(str(ps)) > 63 or re.search(r"[^!-~]|[\[\](){}<>/%]", str(ps))):
            wrong.append(["postscriptFontName", str(ps), "up to 63 Latin characters without spaces and brackets"])
        if isinstance(i.get("descender"), (int, float)) and i["descender"] > 0:
            wrong.append(["descender", f"{i['descender']:g}", "a negative number: it lies below the baseline"])
        for a, b in (("xHeight", "capHeight"), ("capHeight", "ascender")):
            if isinstance(i.get(a), (int, float)) and isinstance(i.get(b), (int, float)) and i[a] > i[b] * 1.15 > 0:
                wrong.append([a, f"{i[a]:g}", f"not far above {b} ({i[b]:g})"])
        if re.search(r"italic", str(i.get("styleName") or ""), re.I) and not i.get("italicAngle"):
            wrong.append(["italicAngle", "0", "the slant of the italic, a negative number"])
        if _number(i.get("italicAngle")) > 0:
            wrong.append(["italicAngle", f"{_number(i['italicAngle']):g}", "a negative number for a slant to the right"])
        return {"missing": missing, "wrong": wrong}

    def _unicodes(self, exported):
        """Code points given to more than one glyph: [code point, glyph names]."""
        by = defaultdict(list)
        for n in exported:
            for cp in dict.fromkeys(self.glyphs[n]["unicodes"]):
                by[cp].append(n)
        return [[cp, names] for cp, names in sorted(by.items()) if len(names) > 1]

    def _fractional(self, exported):
        """Values off the unit grid, per glyph: how many points, handles, anchors, component shifts, and whether the width."""
        out, shown = [], 0
        off = lambda *vs: any(v != int(v) for v in vs)
        for n in exported:
            g = self.glyphs[n]
            pts = [(x, y) for c in g["contours"] for x, y, _, _ in c if off(x, y)]
            anchors = [(name, x, y) for name, x, y in g["anchors"] if off(x, y)]
            shifts = sum(1 for _, t in g["components"] if off(t[4], t[5]))
            wide = off(g["width"])
            if pts or anchors or shifts or wide:
                row = {"glyph": n, "points": len(pts), "anchors": len(anchors), "components": shifts, "width": g["width"] if wide else None}
                if shown < KEEP_POINTS and (pts or anchors):
                    row["at"] = [[x, y] for x, y in pts[:12]] + [[x, y] for _, x, y in anchors[:4]]
                    shown += 1
                out.append(row)
        return out

    def _open(self, exported):
        """Open contours with more than a point: [glyph, count, [start and end]]."""
        out = []
        for n in exported:
            found = [c for c in self.glyphs[n]["contours"] if c[0][2] == "move"]
            if found:
                out.append([n, len(found), [[c[0][0], c[0][1], c[-1][0], c[-1][1]] for c in found[:6]]])
        return out

    def _anchors(self, exported):
        marks, takes = self.categories()
        given, wanted, twice, inert = defaultdict(list), defaultdict(list), [], []
        cats = bool(self.lib.get("public.openTypeCategories"))
        for n in exported:
            names = [a[0] for a in self.glyphs[n]["anchors"]]
            again = sorted(k for k, c in Counter(names).items() if c > 1 and k)
            if again:
                twice.append([n, again])
            for name in dict.fromkeys(names):
                if "#" in name:  # Glyphs keeps notes for itself in such anchors
                    continue
                if name.startswith("_") and len(name) > 1:
                    wanted[name[1:]].append(n)
                elif name:
                    given[name].append(n)
            if cats and n not in marks and not takes(n) and any(a and not a.startswith("_") for a in names):
                inert.append(n)
        # a mark whose anchor no letter offers attaches to nothing
        lonely = [[k, sorted(ns)] for k, ns in sorted(wanted.items()) if k not in given]
        return {"twice": twice, "lonely": lonely if given else [], "no_bases": bool(wanted) and not given, "marks": sorted(set(sum(wanted.values(), []))),
                "inert": [n for n in inert if any(a[0] in wanted for a in self.glyphs[n]["anchors"])]}

    def _kerning(self):
        """Kerning that names what is not there, and glyphs in two groups of one side."""
        sides = ({}, {})
        for a, seconds in self.kerning.items():
            sides[0][a] = 1
            for b in seconds:
                sides[1][b] = 1
        for g in self.groups:
            for k in (0, 1):
                if g.startswith(f"public.kern{k + 1}."):
                    sides[k][g] = 1
        lost = sorted({n for side in sides for n in side if n not in self.groups and n not in self.glyphs})
        members, double = {}, []
        for k, side in enumerate(sides):
            of = defaultdict(list)
            for g in sorted(x for x in side if x in self.groups):
                gone = [n for n in self.groups[g] if n not in self.glyphs]
                if gone:
                    members[g] = gone
                for n in dict.fromkeys(self.groups[g]):
                    of[n].append(g)
            double += [[n, "first" if k == 0 else "second", gs] for n, gs in sorted(of.items()) if len(gs) > 1 and n in self.glyphs]
        pairs = sum(1 for a, s in self.kerning.items() for b in s if a in lost or b in lost)
        return {"lost": lost, "lost_pairs": pairs, "members": members, "double": double}


def _first_line(exc):
    return next((line.strip() for line in str(exc).splitlines() if line.strip()), type(exc).__name__)[:300]



# ------------------------------------------------------------------ designspace

def _designspace(path, rel, ufos):
    """What a designspace says: its masters, where they are, and what is wrong with it before any master is opened."""
    from fontTools.designspaceLib import DesignSpaceDocument
    out = {"path": rel, "masters": [], "axes": [], "problems": [], "error": None, "home": None, "instances": 0}
    try:
        with open(path, "rb") as fh:
            doc = DesignSpaceDocument.fromstring(fh.read())
    except Exception as exc:
        out["error"] = f"the designspace cannot be read ({_first_line(exc)})"
        return out
    bad = out["problems"]
    axes, default = {}, {}
    for a in doc.axes:
        discrete = hasattr(a, "values")
        ends = (min(a.values), max(a.values)) if discrete else (a.minimum, a.maximum)
        name = a.name or a.tag or "?"
        if not a.tag or len(a.tag) != 4:
            bad.append(f"axis {name}: the tag {a.tag!r} is not four characters")
        if None in ends or a.default is None or not ends[0] <= a.default <= ends[1]:
            bad.append(f"axis {name}: the default {a.default} is not between {ends[0]} and {ends[1]}")
            continue
        steps = sorted(a.map or [])
        if any(q[1] < p[1] for p, q in zip(steps, steps[1:])):
            bad.append(f"axis {name}: its map goes back and forth")
        design = sorted((a.map_forward(ends[0]), a.map_forward(ends[1])))
        axes[a.name] = design
        default[a.name] = a.map_forward(a.default)
        out["axes"].append([a.tag, ends[0], a.default, ends[1]])
    if not doc.axes:
        bad.append("it has no axes")
    seen = {}
    for s in doc.sources:
        name = s.styleName or s.name or s.filename or "?"
        # as in fontTools: a coordinate that is not given is the default one
        at = {k: (s.location or {}).get(k, v) for k, v in default.items()}
        inside = posixpath.normpath(posixpath.join(posixpath.dirname(rel), s.filename)) if s.filename else None
        full = os.path.normpath(os.path.join(os.path.dirname(path), *s.filename.split("/"))) if s.filename else None
        while inside and inside.startswith("../"):
            inside = inside[3:]
        # the same master may have been given itself, under the path the person sees
        same = next((r for r, p in ufos.items() if full and os.path.normpath(p) == full), None)
        master = {"name": name, "path": same or inside, "abs": full, "layer": s.layerName, "location": at}
        out["masters"].append(master)
        for k, v in at.items():
            if not axes[k][0] - 1e-6 <= v <= axes[k][1] + 1e-6:
                bad.append(f"master {name}: {k} {v:g} is outside the axis ({axes[k][0]:g} to {axes[k][1]:g})")
        key = tuple(sorted(at.items()))
        if key in seen and default:
            bad.append(f"masters {seen[key]} and {name} stand at the same place")
        seen.setdefault(key, name)
        master["default"] = bool(default) and all(abs(at[k] - v) < 1e-6 for k, v in default.items()) and not s.layerName
    if not doc.sources:
        out["error"] = "the designspace names no masters"
    elif default and not any(m["default"] for m in out["masters"]):
        bad.append("no master stands at the default of the axes: " + ", ".join(f"{k} {v:g}" for k, v in default.items()))
    names = Counter()
    for i in doc.instances:
        out["instances"] += 1
        label = i.styleName or i.name or "?"
        at = {k: (i.location or {}).get(k, v) for k, v in default.items()}
        for k, v in at.items():
            v = v[0] if isinstance(v, tuple) else v
            if not axes[k][0] - 1e-6 <= v <= axes[k][1] + 1e-6:
                bad.append(f"instance {label}: {k} {v:g} is outside the axis ({axes[k][0]:g} to {axes[k][1]:g})")
        if not i.styleName:
            bad.append(f"instance {i.name or out['instances']}: it has no style name")
        names[(i.familyName, i.styleName)] += 1
    bad += [f"{n} instances are called {style}" for (_, style), n in names.items() if n > 1 and style]
    return out


def _shape(g):
    """What must be the same in every master: contours with the kinds of their points, components, in order."""
    return ([(len(c), c[0][2] == "move", "".join((p[2] or "-")[0] for p in c)) for c in g["contours"]], [b for b, _ in g["components"]])


def _difference(a, b):
    (ca, ba), (cb, bb) = _shape(a), _shape(b)
    if len(ca) != len(cb):
        return f"{len(ca)} and {len(cb)} contours"
    if ba != bb:
        return "different components" if sorted(ba) != sorted(bb) else "components in another order"
    for n, (p, q) in enumerate(zip(ca, cb), 1):
        if p[0] != q[0]:
            return f"contour {n}: {p[0]} and {q[0]} points"
        if p != q:
            # the same points from another start are one click to repair, other kinds of points are not
            turned = any(p[2] == q[2][k:] + q[2][:k] for k in range(1, len(q[2])))
            return f"contour {n}: another start point" if turned else f"contour {n}: other kinds of points"
    return None


def _compare_masters(project, sources):
    """Do the masters fit together? What is found is kept in the project; its home becomes the default master."""
    masters = []
    for m in project["masters"]:
        u = sources.get(m["path"])
        m.pop("abs")
        if u is None:
            project["problems"].append(f"master {m['name']}: {m['path'] or 'no file name'} is not there or cannot be read")
            m["path"] = None
            continue
        if m["layer"]:
            glyphs = u.layer(m["layer"])
            if glyphs is None:
                project["problems"].append(f"master {m['name']}: {m['path']} has no layer {m['layer']}")
                continue
        else:
            glyphs = u.glyphs
        masters.append((m, u, glyphs))
    full = [x for x in masters if not x[0]["layer"]]
    if not full:
        return
    lead = next((x for x in full if x[0]["default"]), full[0])
    project["home"] = lead[0]["path"]
    if len(masters) < 2:
        return
    differ, absent, anchors = {}, {}, {}
    for m, u, glyphs in masters:
        if m is lead[0]:
            continue
        for n, g in glyphs.items():
            if n in lead[2] and n not in u.skip:
                what = _difference(lead[2][n], g)
                if what:
                    differ.setdefault(n, []).append([m["name"], what])
                names = lambda x: {a[0] for a in x["anchors"]}
                if not m["layer"] and names(lead[2][n]) != names(g):
                    anchors.setdefault(n, []).append([m["name"], sorted(names(lead[2][n]) ^ names(g))])
        if not m["layer"]:  # a layer holds only the glyphs that need it
            gone, extra = sorted(set(lead[2]) - set(glyphs)), sorted(set(glyphs) - set(lead[2]))
            if gone or extra:
                absent[m["name"]] = [gone, extra]
    upms = {m["name"]: u.info.get("unitsPerEm") for m, u, _ in full}
    if len({str(v) for v in upms.values()}) > 1:
        project["problems"].append("the masters have different units per em: " + ", ".join(f"{k} {v}" for k, v in upms.items()))
    project.update(lead=lead[0]["name"], differ=dict(sorted(differ.items())), absent=absent, anchors=dict(sorted(anchors.items())),
                   compared=len(lead[2]))
