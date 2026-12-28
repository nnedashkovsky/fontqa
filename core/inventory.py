"""Inventory of a delivery: which files, which families, which lineages.

This is the first page of every report (RT opens the same way: "100 files: 24
static weights x App / Desktop / Web woff / woff2, plus 4 VF"). It is not a
check yet; it only states what was received, with hashes, so the report can
name its inputs exactly. RT once compared a package against a stale build
config and nothing in their report showed it; hashes here make that visible.

Paths are relative to the parent of the folder that was given (or dropped), so
the terminal and the browser name the same file the same way and their outputs
can be compared key by key.
"""

import hashlib
import os
import sys
from collections import Counter, defaultdict

import fontTools

from . import VERSION, sources
from .facts import FONT_EXTENSIONS, file_facts

LINEAGES = {"app": "App", "desktop": "Desktop", "web": "Web"}


def facts_rev():
    """A fingerprint of the code that reads fonts into facts.

    The browser caches facts per font; keyed by this, a change to them makes
    every cached entry stale by itself, whether or not the version was bumped.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    digest = hashlib.sha256()
    for fn in ("facts.py", "sources.py"):
        with open(os.path.join(here, fn), "rb") as fh:
            digest.update(fh.read())
    return digest.hexdigest()[:12]


def environment():
    return {
        "tool": "Font QA",
        "core": VERSION,
        "facts_rev": facts_rev(),
        "fontTools": fontTools.version,
        "python": sys.version.split()[0],
        "env": "browser" if sys.platform == "emscripten" else "terminal",
    }


def collect(inputs, progress=None):
    """(abs path, relpath) for every font and source under the given files and folders.

    A .ufo folder, a .designspace with its masters, or an archive of either is compiled into scratch fonts
    (core/sources.py): the absolute path is then that of the scratch file, the relative one that of the source.
    Archives are opened when they are given themselves, not when a folder happens to hold one.
    """
    found, ufos, spaces, broken = [], [], [], []

    def take(path, rel):
        name = os.path.basename(path)
        if os.path.isdir(path):
            if sources.is_ufo(name):
                ufos.append((path, rel))
                return
            for fn in sorted(os.listdir(path)):
                if not fn.startswith("."):
                    take(os.path.join(path, fn), f"{rel}/{fn}")
        elif name.lower().endswith(FONT_EXTENSIONS):
            found.append((path, rel))
        elif name.lower().endswith(".designspace"):
            spaces.append((path, rel))

    for item in inputs:
        item = os.path.abspath(item)
        if sources.is_zip(item):
            try:
                for path, rel in sources.unpack(item, os.path.basename(item), sources._scratch_folder()):
                    take(path, rel)
            except sources.SourceError as exc:
                broken.append((os.path.basename(item), str(exc)))
        elif os.path.exists(item):
            take(item, os.path.basename(item))
    if ufos or spaces or broken:
        found += sources.prepare(ufos, spaces, broken, progress)
    return sorted(found, key=lambda t: t[1])


def lineage(relpath, fmt):
    """App / Desktop / Web from the folder names; web formats imply Web."""
    for part in relpath.lower().split("/")[:-1]:
        for token, name in LINEAGES.items():
            if part == token or part.startswith(token + " ") or part.endswith(" " + token):
                return name
    if fmt in ("WOFF", "WOFF2"):
        return "Web"
    return None


def facts_for(paths, cached=None, progress=None, shas=None):
    """Facts for (abs, rel) paths; `cached` maps sha256 -> facts from an earlier run, `shas` relative paths -> the hash of a
    file that somebody has counted already."""
    out = []
    for n, (abspath, relpath) in enumerate(paths):
        if progress:
            progress(n, len(paths), relpath)
        known = (cached or {}).get((shas or {}).get(relpath))
        if known:
            out.append(dict(known, path=relpath))
            continue
        with open(abspath, "rb") as fh:
            data = fh.read()
        f = None
        if cached:
            hit = cached.get(hashlib.sha256(data).hexdigest())
            if hit:
                f = dict(hit, path=relpath)
        out.append(f or file_facts(abspath, relpath, data))
    return out


def build(facts, role="target", references=None):
    """Inventory from per-file facts. `references` are inventoried separately."""
    files = sorted(facts, key=lambda f: f["path"])
    for f in files:
        f["lineage"] = lineage(f["path"], f.get("format"))
    inv = {
        "environment": environment(),
        "title": title(files),
        "role": role,
        "files": files,
        "families": _families(files),
        "summary": _summary(files),
    }
    if references is not None:
        inv["references"] = build(references, role="reference")
    return inv


def title(files):
    """'Acme Sans' for Acme Sans, Acme Sans App, Acme Sans VF…: the shared words. The name of the project, as far as files tell."""
    fams = []
    for f in files:
        fam = "" if "error" in f else f["names"]["windows"].get("16") or f["style"]["family"] or "?"
        if fam not in fams and len(fam) > 1 and fam.isprintable():
            fams.append(fam)
    if len(fams) <= 1:
        return fams[0] if fams else ""
    common = []
    for parts in zip(*(f.split() for f in fams)):
        if len(set(parts)) != 1:
            break
        common.append(parts[0])
    return " ".join(common) if common else f"{fams[0]} and {len(fams) - 1} more"


def _style_key(f):
    st = f.get("style", {})
    var = bool(f.get("variation"))
    return (st.get("subfamily") or "?", var)


def _families(files):
    fams = defaultdict(list)
    for f in files:
        if "error" not in f:
            fams[f["style"]["family"] or "?"].append(f)
    out = []
    for family in sorted(fams):
        members = fams[family]
        styles = defaultdict(list)
        for f in members:
            styles[_style_key(f)].append(f)
        def order(kv):
            st = kv[1][0]["style"]
            return (kv[0][1], st["weight_class"] or 0, "ITALIC" in (st["fs_selection"] or []), kv[0][0])

        style_rows = []
        for (sub, var), fs in sorted(styles.items(), key=order):
            st = fs[0]["style"]
            dupes = Counter((x["lineage"], x["format"]) for x in fs)
            style_rows.append({
                "subfamily": sub,
                "variable": var,
                "weight_class": st["weight_class"],
                "italic": "ITALIC" in (st["fs_selection"] or []),
                "files": [{"path": x["path"], "format": x["format"], "lineage": x["lineage"]} for x in fs],
                "duplicates": sorted(f"{k[0] or '—'}/{k[1]}" for k, n in dupes.items() if n > 1),
            })
        by_format = defaultdict(set)
        for f in members:
            by_format[f["format"]].add((f["glyphs"]["count"], f["glyphs"]["cmap"]))
        out.append({
            "family": family,
            "styles": style_rows,
            "formats": dict(sorted(Counter(f["format"] for f in members).items())),
            "lineages": dict(sorted(Counter(f["lineage"] or "—" for f in members).items())),
            "glyph_sets": {fmt: [list(t) for t in sorted(v)] for fmt, v in sorted(by_format.items())},
        })
    return out


def _summary(files):
    ok = [f for f in files if "error" not in f]
    return {
        "files": len(files),
        "fonts": len(ok),
        "errors": len(files) - len(ok),
        "bytes": sum(f["size"] for f in files),
        "formats": dict(sorted(Counter(f["format"] or "?" for f in files).items())),
        "lineages": dict(sorted(Counter(f["lineage"] or "—" for f in files).items())),
        "families": len({f["style"]["family"] for f in ok}),
        "variable": sum(1 for f in ok if f.get("variation")),
    }


def compare(a, b, ignore=("environment",)):
    """Key-by-key difference of two JSON results (inventory, probe, shaping).

    Lists of dicts that carry a "path" are matched by path, so one missing file
    does not shift every later comparison.
    """
    diffs = []

    def walk(x, y, where):
        if isinstance(x, dict) and isinstance(y, dict):
            for k in sorted(set(x) | set(y)):
                if not where and k in ignore:
                    continue
                if k not in x:
                    diffs.append({"at": f"{where}.{k}".lstrip("."), "a": "(missing)", "b": _short(y[k])})
                elif k not in y:
                    diffs.append({"at": f"{where}.{k}".lstrip("."), "a": _short(x[k]), "b": "(missing)"})
                else:
                    walk(x[k], y[k], f"{where}.{k}")
        elif (isinstance(x, list) and isinstance(y, list) and x and y
              and all(isinstance(i, dict) and "path" in i for i in x + y)):
            walk({i["path"]: i for i in x}, {i["path"]: i for i in y}, where)
        elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
            for i, (p, q) in enumerate(zip(x, y)):
                walk(p, q, f"{where}[{i}]")
        elif x != y:
            diffs.append({"at": where.lstrip("."), "a": _short(x), "b": _short(y)})

    walk(a, b, "")
    return {"same": not diffs, "differences": len(diffs), "diffs": diffs[:500]}


def _short(v):
    s = repr(v)
    return v if len(s) <= 160 else s[:157] + "..."
