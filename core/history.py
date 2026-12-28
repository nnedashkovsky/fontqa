"""The builds of a project, one after another: what the last one brought, and in which of them a glyph changed.

An entry is what an inspection leaves behind: when it was, the files by their hashes, the checks that ran and what they
found. Held against the entry of an earlier build a report says which findings are new, which have grown and which are gone
(`since`). A snapshot of every build (core/snapshot.py) answers another question: `track` tells in which build a glyph or a
kerning pair became what it is.
"""

import json
import re

from . import changes, decisions

SCHEMA = "fontqa/history 1"
KEEP = 200       # entries of a history file
FULL = 3         # the last ones keep everything their findings were about; older ones the findings only


class HistoryError(ValueError):
    pass


# ------------------------------------------------------------------ an entry

def entry(result, when):
    """What stays of an inspection. `when` is the time as the reader should see it."""
    v, scope = result["summary"]["verdict"], result["scope"]
    return {
        "when": when, "made": result["made"], "title": result["title"], "core": result["environment"]["core"], "level": result["level"],
        "partial": scope["partial"], "ran": [c["id"] for c in result["checks"] if c["performed"]],
        "files": {x["path"]: x["sha256"][:16] for x in result["inputs"]}, "styles": sorted({x["style"] for x in result["inputs"]}),
        "versions": sorted({str(r["values"]["Version"]).replace("Version ", "") for r in result["fonts"]["rows"] if r["values"]["Version"]}),
        "counts": {k: v[k] for k in ("fix", "confirm", "ok", "release", "settled")},
        "findings": [{"check": i["check"], "key": i["key"], "title": i["title"], "summary": i["summary"], "action": i["action"], "settled": i["settled"],
                      "first": i["first_seen"], "seen": i["about"]} for i in result["issues"]],
    }


def merge(old, new):
    """One build looked at twice, at another level or with other checks: the last answer of every check. What an older Font QA found is let go."""
    if old["core"] != new["core"]:
        return {**new, "when": old["when"]}
    return {**new, "when": old["when"], "ran": new["ran"] + [c for c in old["ran"] if c not in new["ran"]],
            "findings": new["findings"] + [f for f in old["findings"] if f["check"] not in new["ran"]]}


def same_files(a, b):
    return a["files"] == b["files"]


def files_of(all_facts):
    """The files of a build as an entry has them, before there is one."""
    return {f["path"]: (f.get("source") or f)["sha256"][:16] for f in all_facts}


# ------------------------------------------------------------------ against the build before

def _files(before, now):
    """{changed, added, gone}: by path; a folder with another name (v1.2 -> v1.3) is seen through when the file names are all different ones."""
    a, b = before["files"], now["files"]
    if not set(a) & set(b):
        base = lambda d: {p.rsplit("/", 1)[-1]: h for p, h in d.items()}
        if len(base(a)) == len(a) and len(base(b)) == len(b):
            a, b = base(a), base(b)
    return {"changed": sorted(p for p in b if p in a and a[p] != b[p]), "added": sorted(set(b) - set(a)), "gone": sorted(set(a) - set(b))}


def since(before, result):
    """Writes into every finding what is new about it since `before`, and returns the summary for the head of the report.

    Only what both inspections asked is compared: a finding of a check that did not run then is not called new, and one of a
    style that is not here now is not called gone."""
    now = entry(result, "")
    ran = set(before["ran"]) & set(now["ran"])
    then = [f for f in before["findings"] if f["check"] in ran]
    out = {"when": before["when"], "core": before["core"] if before["core"] != now["core"] else None, "files": _files(before, now),
           "new": [], "more": [], "gone": [], "unasked": 0}
    met = []
    for issue in result["issues"]:
        issue["since"] = None
        if issue["check"] not in ran:
            out["unasked"] += 1
            continue
        twins = [f for f in then if decisions.same(f, {"check": issue["check"], "key": issue["key"], "seen": issue["about"]})]
        met += twins
        if not twins:
            issue["since"] = {"state": "new", "more": {}}
            out["new"].append(issue["id"])
            continue
        issue["first_seen"] = min([f.get("first") or before["when"][:10] for f in twins])
        known = {}
        for f in twins:
            for style, items in f["seen"].items():
                known.setdefault(style, []).extend(items)
        fresh = decisions.more(issue["about"], known)
        if fresh:
            issue["since"] = {"state": "more", "more": fresh}
            out["more"].append(issue["id"])
    here = set(now["styles"])
    out["gone"] = [{k: f[k] for k in ("check", "title", "summary", "action", "settled")} for f in then if f not in met and (not f["seen"] or set(f["seen"]) & here)]
    return out


# ------------------------------------------------------------------ a file of entries (the terminal; the page keeps its own)

def check(data):
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("builds"), list):
        raise HistoryError("this file is not a history of Font QA")
    return data


def previous(data, all_facts):
    """The last entry of other files than these: the build before."""
    now = files_of(all_facts)
    return next((b for b in reversed(data["builds"]) if b["files"] != now), None)


def add(data, now):
    """The history with this build in it; looked at once more it stays one build."""
    builds = list((data or {"builds": []})["builds"])
    if builds and same_files(builds[-1], now):
        now = merge(builds.pop(), now)
    builds.append(now)
    old = [{**b, "findings": [{**f, "seen": {}} for f in b["findings"]]} for b in builds[-KEEP:-FULL]]
    return {"schema": SCHEMA, "builds": old + builds[-FULL:]}


# ------------------------------------------------------------------ one glyph through all builds

def steps(snaps):
    """What every build changed against the one before it, in numbers. `snaps`: [(name, snapshot)] from the oldest on."""
    out = []
    for (a, one), (b, two) in zip(snaps, snaps[1:]):
        r = changes.compare(changes.Side(saved=one), changes.Side(saved=two), today="")
        glyphs = lambda *keys: len({g[0] if isinstance(g, list) else g["glyph"] for s in r["styles"] for k in keys for g in s["glyphs"][k]})
        out.append({"from": a, "to": b, "styles": len(r["styles"]), "changed": sum(s["changed"] for s in r["styles"]), "added": glyphs("added"), "gone": glyphs("gone"),
                    "redrawn": glyphs("redrawn"), "widths": glyphs("widths"), "pairs": sum(s["kerning"]["pairs"] for s in r["styles"]),
                    "breaks": [w["title"] for w in r["warnings"] if w["level"] == "breaks"]})
    return out


def parse(text):
    """What to look for: ('glyph', 'Ж'), ('pair', 'A', 'V'). One character, U+0416, /name; two of them, with a space or not, are a pair."""
    parts = re.findall(r"[Uu]\+[0-9A-Fa-f]{4,6}|/[^\s/]+|\S", text.strip())
    parts = [chr(int(p[2:], 16)) if re.fullmatch(r"[Uu]\+[0-9A-Fa-f]{4,6}", p) and int(p[2:], 16) < 0x110000 else p for p in parts]
    if not parts or len(parts) > 2:
        raise HistoryError("give one character or two: Ж, AV, U+0416, /name")
    return ("glyph" if len(parts) == 1 else "pair", *parts)


def _glyph(record, what):
    """The name a record has for a character or for '/name'."""
    if len(what) > 1 and what.startswith("/"):
        return what[1:] if what[1:] in record["glyphs"] else None
    return next((n for n, g in record["glyphs"].items() if ord(what) in g[0]), None)


def _value(record, one, two):
    a, b = _glyph(record, one), _glyph(record, two)
    if a is None or b is None:
        return None
    k = record["kerning"]
    left = {i for i, names in enumerate(k["left"]) if a in names}
    right = {i for i, names in enumerate(k["right"]) if b in names}
    return sum(v for i, j, v in k["cells"] if i in left and j in right)


def has(snap, text):
    """Whether a build has the glyph, or both glyphs of the pair."""
    kind, *what = parse(text)
    return any(all(_glyph(s, w) is not None for w in what) for s in snap["styles"])


def track(snaps, text):
    """[{"build", "before", "style", "said"}]: every build in which the glyph or the pair changed, and how. `snaps` are gone through once."""
    kind, *what = parse(text)
    out, last, start = [], {}, True
    for name, snap in snaps:
        here = {(s["label"], s["kind"]) for s in snap["styles"]}
        for key in [k for k in last if k not in here]:
            before, was = last.pop(key)
            if was is not None:
                out.append({"build": name, "before": before, "style": key[0], "said": "the style is gone"})
        for s in snap["styles"]:
            key = (s["label"], s["kind"])
            if kind == "pair":
                now = _value(s, *what)
            else:
                g = _glyph(s, what[0])
                now = None if g is None else s["glyphs"][g]
            if key in last:
                before, was = last[key]
                said = _pair_said(was, now) if kind == "pair" else _glyph_said(was, now)
                if said:
                    out.append({"build": name, "before": before, "style": s["label"], "said": said})
            elif not start and now is not None:
                out.append({"build": name, "before": None, "style": s["label"], "said": "the style is new"})
            last[key] = name, now
        start = False
    unique = []
    for x in out:  # OTF and TTF of one style say the same
        if x not in unique:
            unique.append(x)
    return unique


def _pair_said(was, now):
    if was == now:
        return ""
    show = lambda v: "no such pair" if v is None else f"{v:+d}" if v else "0"
    return f"kerning {show(was)} → {show(now)}"


def _glyph_said(was, now):
    if was is None or now is None:
        return "" if was is now else "added" if was is None else "gone"
    said = []
    if was[1] != now[1]:
        said.append(f"width {was[1]} → {now[1]}")
    if was[2] != now[2]:
        said.append("emptied" if not now[2] else "drawn" if not was[2] else "redrawn")
        if was[3] and now[3] and was[3][3] != now[3][3]:
            said.append(f"top {was[3][3]} → {now[3][3]}")
        if was[3] and now[3] and was[3][1] != now[3][1]:
            said.append(f"bottom {was[3][1]} → {now[3][1]}")
    return ", ".join(said)


def rows(entries):
    """The builds for a list, from the oldest on: what each held and which of its files were other ones than in the build before."""
    return [{**{k: b[k] for k in ("when", "made", "level", "partial", "versions", "counts", "core")}, "files": len(b["files"]), "since": _files(before, b) if before else None}
            for before, b in zip([None, *entries], entries)]


def load(path):
    with open(path, encoding="utf-8") as fh:
        try:
            return check(json.load(fh))
        except json.JSONDecodeError:
            raise HistoryError(f"{path} cannot be read")


def table(entries):
    """The builds as lines for the terminal."""
    rows = [["Build", "Checked", "Version", "Files", "Fix", "Confirm", "Settled"]]
    for n, b in enumerate(entries, 1):
        c = b["counts"]
        rows.append([str(n), b["when"], ", ".join(b["versions"][:3]) or "—", str(len(b["files"])), str(c["fix"]), str(c["confirm"]), str(c["settled"])])
    wide = [max(len(r[k]) for r in rows) for k in range(len(rows[0]))]
    return "\n".join("  ".join(x.ljust(w) for x, w in zip(r, wide)).rstrip() for r in rows)

