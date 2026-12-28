"""One is not like the others: the findings of a family as a table, a glyph in every row and a style in every column.

The list of findings is sorted by what is wrong. A drawing is corrected glyph by glyph and master by master, and a fault that
one weight has and seven have not is seen at once when the eight stand side by side. Collected here is what concerns no more
than a quarter of the styles; what more of them have is how the family is drawn or exported, and stays in the list alone.

Built from the hits of a run, so the terminal and the browser have the same table. The page draws it (web/app/family.js),
with the glyphs from the fonts themselves (bench.beside).
"""

import re

from . import family, tracks
from .checks import family_key
from .fontview import glyph_label

FEW = 3        # styles from which on "the others" means something
CROWD = 40     # glyphs of one finding in one style; more is a matter of the whole style
ROWS = 100     # of one finding
TOGETHER = {"outline.other_style": 2}  # styles that one slip concerns: a drawing left over from another style is named in both


def table(issues, views, status):
    """[{"family", "styles", "groups", "whole"}] for every family of three static styles or more, sources apart from fonts.

    "styles": [{"name", "files"}], from the narrow to the wide, the upright before the italic, the light before the heavy.
    "groups": one for a finding, in the order of the report: {"key": of the finding, "rows": [{"of": code points or glyph names,
    "how": "" | "kern" | "set" (a mark placed by the anchors), "odd": [{"style", "file", "text"}]}], "more": rows left out}.
    "whole": [{"key", "style", "file", "text"}], what concerns a style altogether and not some glyphs of it.
    """
    by_rel, out = {v.rel: v for v in views}, []
    for styles in _families(views):
        at = {v.rel: n for n, r in enumerate(styles) for v in r.views}
        odd = lambda n, rel, text: {"style": styles[n].label, "file": rel, "text": text}
        groups, whole, told, spread, read = [], [], set(), {}, []
        for issue in issues:
            asked = {at[rel] for rel, said in status[issue["check"]].items() if rel in at and said != "n/a"}
            if issue["action"] == "ok" or len(asked) < FEW:
                continue
            few, found, others, same = max(TOGETHER.get(issue["check"], 1), len(asked) // 4), {}, {}, NUMBER.sub("", issue["key"])
            for hit, files in issue["_hits"]:
                here = {}  # one file speaks for a style, the one that opens fastest
                for v in sorted((by_rel[rel] for rel in files or () if rel in at), key=_quick):
                    here.setdefault(at[v.rel], v)
                for n, v in here.items():
                    glyphs = _glyphs(hit, v, issue["cause"] == "Kerning")
                    for item in glyphs:
                        spread.setdefault((same, item), set()).add(n)
                        if not hit.names and (c := item[0][0]) not in v.cmap:  # a long list is cut in the finding: the fonts know who lacks it
                            spread[same, item].update(k for k, r in enumerate(styles) if c not in r.views[0].cmap)
                    if not 0 < len(glyphs) <= CROWD:
                        others.setdefault(n, (v.rel, hit.summary))
                        continue
                    for place, (item, text) in enumerate(glyphs.items()):
                        first, by = found.setdefault(item, [place, {}])
                        found[item][0] = min(first, place)
                        by.setdefault(n, (v.rel, text))
            read.append((issue, few, found, others, same))
        for issue, few, found, others, same in read:
            rows = []
            for (of, how), (_, by) in sorted(found.items(), key=lambda kv: kv[1][0]):  # the worst of every style before the rest of any
                new = [(n, rel, text) for n, (rel, text) in sorted(by.items()) if not text or (of, n, text) not in told]
                if len(spread[same, (of, how)]) <= few and new:
                    told.update((of, n, text) for n, _, text in new)
                    rows.append({"of": list(of), "how": how, "odd": [odd(*x) for x in new]})
            if rows:
                groups.append({"key": issue["key"], "rows": rows[:ROWS], "more": max(0, len(rows) - ROWS)})
            if len(others) <= few:
                whole += [{"key": issue["key"], **odd(n, *said)} for n, said in sorted(others.items())]
        out.append({"family": styles[0].views[0].family, "styles": [{"name": r.label, "files": [v.rel for v in r.views]} for r in styles],
                    "groups": groups, "whole": whole})
    return out


def _families(views):
    groups = {}
    for v in views:
        if v.ok and not v.variable:
            groups.setdefault((family_key(v.family), v.is_source), []).append(v)
    for _, group in sorted(groups.items()):
        styles = family.rungs(group)  # a style in several formats, or in two exports, is one
        if len(styles) >= FEW:
            for r in styles:
                r.views.sort(key=_quick)
            yield sorted(styles, key=lambda r: (r.width, r.slanted, r.weight, r.label))


def _quick(view):
    return view.fmt == "WOFF2", view.rel


CODE = re.compile(r"U\+([0-9A-F]{4,6})\b[^:]*(?:: )?")
NUMBER = re.compile(r"\b\d+ ")  # "31 codepoints missing in some styles" and "57 codepoints …" are one finding, told of two styles


def _glyphs(hit, view, kerning):
    """{(what to draw, how): what is said about it} of a hit in one style; empty when it is not about glyphs."""
    if not hit.names:  # characters: those that are not there have no glyph to name
        codes = [(CODE.match(line), line) for line in map(str, hit.glyphs) if line != "…"]
        return {((cp,), ""): "not in this style" if cp not in view.cmap else line[m.end():]
                for m, line in codes for cp in [int(m[1], 16)]} if all(m for m, _ in codes) else {}
    out, told = {}, len(hit.glyphs) == len(hit.names)
    for n, name in enumerate(hit.names):
        place = hit.places[n] if n < len(hit.places) else {}
        cell = place["cells"][0] if place.get("kind") == "side" else {}
        if cell.get("set"):
            glyphs, how = cell["glyphs"], "set"
        else:
            glyphs, how = (name, "kern" if kerning else "") if isinstance(name, tuple) else ([name], "")
        of = tuple(g if (cp := view.char_of(g)) is None else cp for g in glyphs)
        out.setdefault((of, how), _said(str(hit.glyphs[n]), view, name, of) if told else "")
    return out


def _said(line, view, name, of):
    """What a line of a finding says about its glyph, without the glyph itself: the row shows it already."""
    label = "".join(chr(g) if isinstance(g, int) else g for g in of) if isinstance(name, tuple) else glyph_label(view, name)
    if line.endswith(": " + label):  # Light = Regular: paragraph (U+00B6 ¶)
        styles = line[:-len(label) - 2].split(" = ")
        return "the same drawing as in " + (" and ".join(s for s in styles if s != view.subfamily) if view.subfamily in styles else "another style")
    if re.fullmatch(re.escape(str(name)) + r" [\d.]+", line):  # zero 584
        return line.split()[-1]
    for part in (line, line.partition(": ")[2]):  # Black: To +10 (Regular -60)
        if part.startswith(label):
            return part[len(label):].strip(" :")
    return line.partition(": ")[2] or line
