"""What a project has decided about its findings, kept from build to build (fontqa-decisions.json).

A finding is accepted (it is meant so), called a false alarm, or put on the list of things to fix. A decision holds for
what was seen when it was made: the glyphs of each style, or the values measured. When a later build brings more of it,
the finding is back and says what is new since. A rule that does not fit the project at all is switched off, with a reason.

Nothing is hidden silently: what is settled stands at the end of its track, the verdict counts it, and every format of the
report has it with the reason. The file is plain JSON: it can lie next to the fonts, go to a colleague, be read by the
terminal (`inspect --decisions`).
"""

import hashlib
import json
import re

from . import limits
from .figures import _types

SCHEMA = "fontqa/decisions 1"
FILE = "fontqa-decisions.json"
KINDS = {"accept": "Accepted", "false": "False alarm", "todo": "To fix"}
SETTLES = ("accept", "false")
MANY = 1500     # glyphs of one style listed one by one; more are held as a count and a digest
NOTE = 500      # characters of a reason


class DecisionError(ValueError):
    pass


# ------------------------------------------------------------------ the file

def empty(project=""):
    return {"schema": SCHEMA, "project": project, "decisions": [], "off": [], "limits": {}}


def anything(data):
    """Whether there is anything in it that a report would show."""
    return bool(data and (data["decisions"] or data["off"] or data["limits"]))


def check(data):
    """The decisions of a file in the form this module works with; DecisionError says what is wrong with it."""
    if not isinstance(data, dict) or not str(data.get("schema", "")).startswith("fontqa/decisions"):
        raise DecisionError("this file has no decisions of Font QA in it")
    if data["schema"] != SCHEMA:
        raise DecisionError("these decisions were saved by a newer version of Font QA")
    text = lambda x, limit=NOTE: str(x if x is not None else "")[:limit]
    out = empty(text(data.get("project"), 200))
    for d in data.get("decisions") or []:
        if not (isinstance(d, dict) and d.get("check") and d.get("decision") in KINDS):
            raise DecisionError("a decision in this file names no check, or is none of " + ", ".join(KINDS))
        seen = d.get("seen") if isinstance(d.get("seen"), dict) else {}
        out["decisions"].append({"check": text(d["check"]), "key": text(d.get("key")), "decision": d["decision"], "note": text(d.get("note")), "on": text(d.get("on"), 10),
                                 "title": text(d.get("title")), "summary": text(d.get("summary")),
                                 "seen": {str(style): [str(x) for x in items] for style, items in seen.items() if isinstance(items, list)}})
    for d in data.get("off") or []:
        if isinstance(d, dict) and d.get("check"):
            out["off"].append({"check": text(d["check"]), "why": text(d.get("why")), "on": text(d.get("on"), 10)})
    out["limits"] = limits.read(data.get("limits"))
    return out


def dump(data):
    """The text of the file: a line for each decision and each style, so that a change reads well in version control."""
    line = lambda x: json.dumps(x, ensure_ascii=False)

    def one(d):
        seen = ",\n    ".join(f"{line(style)}: {line(items)}" for style, items in sorted(d["seen"].items()))
        head = ", ".join(f"{line(k)}: {line(v)}" for k, v in d.items() if k != "seen")
        return f"  {{{head},\n   \"seen\": {{{seen}}}}}"
    rows = ",\n".join(map(one, sorted(data["decisions"], key=lambda d: (d["check"], d["key"], d["on"]))))
    off = ",\n".join("  " + line(d) for d in sorted(data["off"], key=lambda d: d["check"]))
    return (f"{{\"schema\": {line(SCHEMA)},\n \"project\": {line(data['project'])},\n \"limits\": {line(data['limits'])},\n \"decisions\": [\n{rows}\n ],\n \"off\": [\n{off}\n ]}}\n"
            .replace("[\n\n ]", "[]"))


# ------------------------------------------------------------------ what a finding is about

def style_of(view, title):
    """'Bold', and 'App Bold' of Acme Sans App: the style without the name all of them share, so a renamed family keeps its decisions."""
    label = view.label()
    label = label[len(title):].strip() if title and label.startswith(title + " ") else label
    return label + (" (variable)" if view.variable else "")


def about(hits, by_rel, title):
    """{style: what the finding is about there}: characters (the names of glyphs differ between a source and a font), names
    where there is no character, else the values measured."""
    out = {}

    def said(view, name):
        if isinstance(name, tuple):
            return " + ".join(said(view, n) for n in name)
        cp = view.char_of(name) if view.ok else None
        return name if cp is None else chr(cp) if _types(cp) else f"U+{cp:04X}"
    for h, files in hits:
        first = by_rel.get(files[0]) if files else None
        items = [said(first, n) for n in h.names] if h.names and first is not None else [str(g) for g in h.glyphs] or [str(h.measured)]
        for rel in files or [""]:
            view = by_rel.get(rel)
            out.setdefault(style_of(view, title) if view is not None and view.ok else rel, set()).update(items)
    return {style: sorted(items) if len(items) <= MANY else [f"{len(items)} glyphs, {_digest(items)}"] for style, items in sorted(out.items())}


def _digest(items):
    return hashlib.blake2b("\n".join(sorted(items)).encode(), digest_size=5).hexdigest()


def more(now, then):
    """{style: what is there now and was not then}."""
    out = {}
    for style, items in now.items():
        known = set(then.get(style, ()))
        fresh = [x for x in items if x not in known]
        if fresh:
            out[style] = fresh
    return out


def same(one, other):
    """Whether two findings, of two builds, are one question. '12 codepoints missing' has become '13 codepoints missing': the
    number does not count, but then there must be something in common, for there may be two such findings in one build."""
    if one["check"] != other["check"]:
        return False
    a, b = (x["key"].split("|", 1)[-1] for x in (one, other))
    if a == b:
        return True
    return re.sub(r"\d+", "#", a) == re.sub(r"\d+", "#", b) and any(set(items) & set(other["seen"].get(style, ())) for style, items in one["seen"].items())


# ------------------------------------------------------------------ applying

def _matching(data, issue):
    asked = {"check": issue["check"], "key": issue["key"], "seen": issue["about"]}
    return [d for d in data["decisions"] if same(d, asked)]


def settle(issues, data):
    """Writes into every finding what was decided about it: `decision`, and `settled` when it holds for all there is now."""
    for issue in issues:
        issue["decision"], issue["settled"], issue["status"], issue["comment"] = None, False, "", ""
        found = _matching(data, issue) if data else []
        if not found:
            continue
        size = lambda d: sum(len(x) for x in more(issue["about"], d["seen"]).values())
        closed = [d for d in found if d["decision"] in SETTLES]
        best = min(closed or found, key=size)
        seen = {}
        for d in closed:  # two findings of one kind may have become one
            for style, items in d["seen"].items():
                seen.setdefault(style, []).extend(items)
        fresh = more(issue["about"], seen) if closed else {}
        issue["settled"] = bool(closed) and not fresh
        issue["decision"] = {"decision": best["decision"], "note": best["note"], "on": best["on"], "more": fresh}
        issue["status"], issue["comment"] = "Open again" if fresh else KINDS[best["decision"]], best["note"]  # columns of the workbook


def unused(issues, data, asked, styles):
    """Decisions nothing in this run answers to although it was asked: `asked` are the ids of the checks that ran, `styles` the
    styles there are now. Of those to fix it is good news; the others are no longer needed."""
    taken = [d for i in issues for d in _matching(data, i)]
    return [d for d in data["decisions"] if d not in taken and d["check"] in asked and (not d["seen"] or set(d["seen"]) & styles)]


# ------------------------------------------------------------------ deciding

def decide(data, issue, kind, note="", on=""):
    """The decisions with this one made; `kind` None takes back what was decided about the finding."""
    left = [d for d in data["decisions"] if d not in _matching(data, issue)]
    if kind is not None:
        if kind not in KINDS:
            raise DecisionError(f"unknown decision {kind!r}")
        left.append({"check": issue["check"], "key": issue["key"].split("|", 1)[-1], "decision": kind, "note": note.strip()[:NOTE], "on": on,
                     "title": issue["title"], "summary": issue["summary"], "seen": issue["about"]})
    return {**data, "decisions": left}


def switch(data, check_id, off, why="", on=""):
    """The decisions with a rule switched off for the project, or on again."""
    left = [d for d in data["off"] if d["check"] != check_id]
    return {**data, "off": left + ([{"check": check_id, "why": why.strip()[:NOTE], "on": on}] if off else [])}


def limit(data, check_id, value):
    """The decisions with a limit of the project's own; the usual one, or None, takes it back."""
    if check_id not in limits.LIMITS:
        raise DecisionError(f"{check_id} has no limit that can be set")
    return {**data, "limits": limits.read({**data["limits"], check_id: limits.LIMITS[check_id].usual if value is None else value})}


def merge(mine, other):
    """Two files of one project: of two decisions about one finding the later one stands, of two limits the one of `other`."""
    out = {**mine, "project": mine["project"] or other["project"], "decisions": list(mine["decisions"]), "off": list(mine["off"]), "limits": {**mine["limits"], **other["limits"]}}
    for kind, alike in (("decisions", same), ("off", lambda a, b: a["check"] == b["check"])):
        for d in other[kind]:
            twin = next((x for x in out[kind] if alike(x, d)), None)
            if twin is None:
                out[kind].append(d)
            elif d["on"] > twin["on"]:
                out[kind][out[kind].index(twin)] = d
    return out
