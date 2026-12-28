"""Checks only a source can answer: what a compiled font no longer shows.

core/sources.py finds all of it while reading the UFO and hands it over in the facts; the checks here say what it means.
"""

import os
import shutil
import tempfile
from collections import Counter

from . import Hit, check
from ..figures import CANDIDATES, place
from ..fontview import glyph_label
from .outline import _dot
from .variable import INTERPOLATION_SAMPLE, interpolation_problems


def source(v):
    return v.is_source


def projects(views):
    """[(view of the default master, what core/sources.py says about a designspace)]"""
    return [(v, d) for v in views if v.ok and v.source for d in v.source["designspaces"]]


def many(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def some(names, most=6):
    names = list(names)
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def total(vs, get, word):
    n = sum(get(v.source) for v in vs)
    return f"{n:,} {word}{'' if n == 1 else 's'} in {many(len(vs), 'source')}"


@check(id="source.files", category="S", scope="file", applies=source, confirm=lambda vs: total(vs, lambda s: s["glyphs"], "glyph") + ", every one with its file",
       title="Every glyph has its file",
       classification="Source / UFO / Glyph files",
       what="every glyph in contents.plist has a .glif file that can be read, and every .glif file belongs to a glyph",
       basis="UFO specification: contents.plist is the only list of glyphs. A glyph without its file is lost in the next build, a file nobody lists is ignored.",
       fix="Copy or export the source again; if the file is really gone, take the glyph from the last good version.", severity="high")
def files(v):
    p = v.source["problems"]
    if p["missing"]:
        yield Hit(key="glyph files are missing", measured=many(len(p["missing"]), "glyph"), expected="a .glif file each", glyphs=p["missing"],
                  summary=f"{many(len(p['missing']), 'glyph')} listed in the source, but the file is not there: {some(p['missing'])}")
    if p["broken"]:
        yield Hit(key="glyph files are damaged", measured="; ".join(f"{n}: {why}" for n, why in p["broken"][:3]), expected="readable files",
                  glyphs=[f"{n}: {why}" for n, why in p["broken"]],
                  summary=f"{many(len(p['broken']), 'glyph file')} cannot be read: {some(n for n, _ in p['broken'])}")
    if p["orphans"]:
        yield Hit(key="files that belong to no glyph", measured=many(len(p["orphans"]), "file"), expected="none", glyphs=p["orphans"], action="ok", severity="low",
                  summary=f"{many(len(p['orphans']), '.glif file')} in the folder belong{'s' if len(p['orphans']) == 1 else ''} to no glyph of the source")


@check(id="source.font_info", category="S", scope="file", applies=source, confirm=lambda vs: f"names, units per em and vertical metrics stated in {many(len(vs), 'source')}",
       title="Font info is filled in",
       classification="Source / UFO / Font info",
       what="family and style name, units per em, ascender, descender, x-height and cap height are given and make sense",
       basis="A compiler takes these values as they are, or guesses the ones that are not there: names in menus and line spacing then come from a guess.",
       fix="Fill in the values in Font Info of your editor.", severity="medium")
def font_info(v):
    info = v.source["info"]
    heights = [k for k in info["missing"] if k in ("xHeight", "capHeight")]
    needed = [k for k in info["missing"] if k not in heights]
    if needed:
        yield Hit(key="font info is missing", measured="no " + ", ".join(needed), expected="a value each", summary=f"font info lacks {', '.join(needed)}")
    if heights:
        yield Hit(key="x-height or cap height is missing", measured="no " + ", ".join(heights), expected="a value each", action="confirm", severity="low",
                  summary=f"font info lacks {' and '.join(heights)}: the compiler puts in a guess")
    for key, value, wanted in info["wrong"]:
        yield Hit(key=f"{key} looks wrong", measured=f"{key} {value}", expected=wanted, summary=f"font info: {key} is {value}, expected {wanted}")


@check(id="source.features", category="S", scope="file", applies=source,
       confirm=lambda vs: f"features.fea compiles in {many(sum(v.source['features']['own'] for v in vs), 'source')}" + (
           f"; {sum(not v.source['features']['own'] for v in vs)} without one" if any(not v.source["features"]["own"] for v in vs) else ""),
       title="Feature code compiles",
       classification="Source / UFO / features.fea",
       what="features.fea compiles with its includes, together with the kerning and the marks of the source",
       basis="Compiled with feaLib of fontTools, which fontmake and RoboFont's exporters use. The first error stops the build, or the font comes out without its features.",
       fix="Correct the line. A name that is not in the source: add the glyph, or take it out of the feature.", severity="high")
def features(v):
    f = v.source["features"]
    if f["error"]:
        e = f["error"]
        names = e.get("glyphs") or []
        what = f"it names {many(len(names), 'glyph')} the source does not have ({some(names)})" if names else e["text"]
        where = f"{e['where']}: " if e["where"] else ""
        yield Hit(key="features.fea does not compile", measured=(where + what)[:300], expected="code that compiles", glyphs=names,
                  summary=f"feature code does not compile. {where}{what}")
    elif f["made"]:
        yield Hit(key="kerning and marks do not compile", measured=f["made"], expected="a font with both", action="confirm",
                  summary=f"features.fea compiles alone, but not together with the kerning and the marks of the source: {f['made']}")


@check(id="source.components", category="S", scope="file", applies=source, confirm=lambda vs: total(vs, lambda s: s["component_count"], "component") + ", every base is there",
       title="Components have their base glyphs",
       classification="Source / UFO / Components",
       what="every component refers to a glyph of the source, and no glyph contains itself",
       basis="A component without a base draws nothing: an accented letter loses its accent, and nothing in the build says so.",
       fix="Add the base glyph, or replace the component with an outline or another component.", severity="high")
def components(v):
    p = v.source["problems"]
    if p["bases"]:
        gone = sorted({b for bs in p["bases"].values() for b in bs})
        yield Hit(key="components without a base glyph", measured=f"no glyph {some(gone)}", expected="a base glyph each",
                  glyphs=[f"{n} ← {', '.join(bs)}" for n, bs in p["bases"].items()], names=list(p["bases"]),
                  places=[place(n, note="without " + ", ".join(bs)) for n, bs in list(p["bases"].items())[:CANDIDATES] if n in v.widths],
                  summary=f"{many(len(p['bases']), 'glyph')} use{'s' if len(p['bases']) == 1 else ''} a component that is not in the source ({some(gone)})")
    if p["loops"]:
        yield Hit(key="components in a circle", measured=some(p["loops"]), expected="no glyph inside itself", glyphs=p["loops"], names=p["loops"],
                  summary=f"{some(p['loops'])}: components lead back to the glyph itself")


@check(id="source.unicodes", category="S", scope="file", applies=source, confirm=lambda vs: f"one glyph for every character in {many(len(vs), 'source')}",
       title="One glyph for one character",
       classification="Source / UFO / Unicode values",
       what="no Unicode value is given to two glyphs",
       basis="A character can lead to one glyph only. Which of the two gets it depends on the compiler.",
       fix="Take the value away from the glyph that should not have it; an alternate is reached through a feature.", severity="high")
def unicodes(v):
    twice = v.source["unicodes"]
    if twice:
        shown = [f"U+{cp:04X}: {', '.join(names)}" for cp, names in twice]
        yield Hit(key="a character with two glyphs", measured=some(shown, 4), expected="one glyph each", glyphs=shown, names=[n for _, ns in twice for n in ns],
                  summary=f"{many(len(twice), 'Unicode value')} given to more than one glyph: {some(shown, 3)}")


@check(id="source.kerning", category="S", scope="file", applies=source, confirm=lambda vs: total(vs, lambda s: s["kern_pairs"], "kerning pair") + ", every glyph is there and in one group of a side",
       title="Kerning names glyphs that are there",
       classification="Source / UFO / Kerning and groups",
       what="kerning pairs and groups name glyphs of the source, and no glyph is in two groups of one side",
       basis="UFO specification: a glyph belongs to one kerning group on each side. In two, which value it gets is chance; pairs with lost glyphs are dropped in silence.",
       fix="Leave the glyph in one group; delete pairs and group members that are gone.", severity="low", action="confirm")
def kerning(v):
    k = v.source["kerning"]
    if k["double"]:
        shown = [f"{n} ({side}): {', '.join(gs)}" for n, side, gs in k["double"]]
        yield Hit(key="a glyph in two kerning groups", measured=many(len(shown), "glyph"), expected="one group on each side", glyphs=shown, names=sorted({n for n, _, _ in k["double"]}),
                  action="fix", severity="medium", summary=f"{many(len(shown), 'glyph')} in two kerning groups of one side: {some(shown, 2)}")
    if k["lost"]:
        yield Hit(key="kerning for glyphs that are not there", measured=f"{many(k['lost_pairs'], 'pair')}, {many(len(k['lost']), 'name')}", expected="none", glyphs=k["lost"],
                  summary=f"{many(k['lost_pairs'], 'kerning pair')} with a glyph or group the source does not have: {some(k['lost'])}")
    if k["members"]:
        gone = sorted({n for ns in k["members"].values() for n in ns})
        yield Hit(key="kerning groups with lost glyphs", measured=many(len(k["members"]), "group"), expected="none",
                  glyphs=[f"{g}: {', '.join(ns)}" for g, ns in k["members"].items()],
                  summary=f"{many(len(k['members']), 'kerning group')} name{'s' if len(k['members']) == 1 else ''} glyphs the source does not have: {some(gone)}")


@check(id="source.anchors", category="S", scope="file", applies=lambda v: v.is_source and bool(v.source and v.source["anchor_count"]),
       confirm=lambda vs: total(vs, lambda s: s["anchor_count"], "anchor") + ", marks and letters fit",
       title="Anchors of marks and letters fit together",
       classification="Source / UFO / Anchors",
       what="an anchor is named once in a glyph, and what a mark attaches with (_top) is offered by some letter (top)",
       basis="The mark feature is made from the anchors: a mark whose anchor no letter has attaches to nothing.",
       fix="Name the anchors alike (top on letters, _top on marks) and delete the spare one.", severity="medium")
def anchors(v):
    a = v.source["anchors"]
    if a["twice"]:
        yield Hit(key="an anchor twice in a glyph", measured=many(len(a["twice"]), "glyph"), expected="one of a name", glyphs=[f"{n}: {', '.join(ks)}" for n, ks in a["twice"]],
                  names=[n for n, _ in a["twice"]], summary=f"{many(len(a['twice']), 'glyph')} with two anchors of one name: " + some(f"{n} ({', '.join(ks)})" for n, ks in a["twice"]))
    if a["lonely"]:
        yield Hit(key="mark anchors no letter offers", measured=", ".join("_" + k for k, _ in a["lonely"]), expected="the same names on letters",
                  glyphs=[f"_{k}: {', '.join(ns)}" for k, ns in a["lonely"]], names=sorted({n for _, ns in a["lonely"] for n in ns}), action="confirm",
                  summary="no letter has the anchor these marks attach to: " + some((f"{k} ({', '.join(ns[:3])}{' …' if len(ns) > 3 else ''})" for k, ns in a["lonely"]), 4))
    if a["no_bases"]:
        yield Hit(key="marks without letters to attach to", measured=f"{many(len(a['marks']), 'mark')}, no letter with an anchor", expected="anchors on letters", action="confirm",
                  names=a["marks"], summary=f"{many(len(a['marks']), 'mark')} have anchors, but no letter does")
    if a["inert"]:
        yield Hit(key="letters the compiler does not attach marks to", measured=many(len(a["inert"]), "glyph"), expected="category base", glyphs=a["inert"], names=a["inert"],
                  summary=f"{many(len(a['inert']), 'glyph')} with anchors, but public.openTypeCategories does not call {'it' if len(a['inert']) == 1 else 'them'} base: "
                          f"marks will not attach ({some(a['inert'])})")


@check(id="source.open_contours", category="S", scope="file", applies=source, confirm=lambda vs: total(vs, lambda s: s["glyphs"], "glyph") + ", every contour closed",
       title="Contours are closed",
       classification="Source / Outlines / Open contours",
       what="no glyph has an open contour",
       basis="A font has closed contours only. A compiler closes an open one with a straight line, or leaves it out.",
       fix="Close the contour, or delete the stray piece.", severity="medium")
def open_contours(v):
    found = v.source["open"]
    if not found:
        return
    skeleton = len(found) >= 20 and len(found) > 0.4 * v.source["glyphs"]
    dots = lambda at: [d for x1, y1, x2, y2 in at for d in (_dot(x1, y1, "open end"), _dot(x2, y2, "open end"))]
    yield Hit(key="open contours", measured=many(len(found), "glyph"), expected="closed contours", glyphs=[f"{glyph_label(v, n)} ×{k}" for n, k, _ in found], names=[n for n, _, _ in found],
              places=[place(n, *dots(at)) for n, _, at in found[:CANDIDATES]], action="confirm" if skeleton else None, severity="low" if skeleton else None,
              summary=f"{many(len(found), 'glyph')} with open contours" + (": it looks like a drawing in single lines, to be expanded before a build" if skeleton else f": {some(n for n, _, _ in found)}"))


@check(id="source.fractional", category="S", scope="file", applies=source, confirm=lambda vs: total(vs, lambda s: s["glyphs"], "glyph") + ", all values whole",
       title="Values on whole units",
       classification="Source / Outlines / Fractional values",
       what="points, handles, anchors, component shifts and widths are whole numbers",
       basis="Compilers round every value by itself: stems and symmetric shapes may end up a unit apart, and curves get a kink.",
       fix="Round the values in the editor and look at the result (Glyphs: Path → Round Coordinates; RoboFont: Round to Integer).", severity="low", action="confirm")
def fractional(v):
    rows = v.source["fractional"]
    if not rows:
        return
    word = lambda r: ", ".join(filter(None, [r["points"] and many(r["points"], "point"), r["anchors"] and many(r["anchors"], "anchor"),
                                             r["components"] and many(r["components"], "component"), r["width"] is not None and f"width {r['width']:g}"]))
    count = Counter()
    for r in rows:
        for k in ("points", "anchors", "components", "width"):
            count[k] += bool(r[k]) if k != "width" else r[k] is not None
    parts = [f"{k} in {n}" for k, n in count.items() if n]
    yield Hit(key="values off the unit grid", measured=", ".join(parts), expected="whole numbers", glyphs=[f"{glyph_label(v, r['glyph'])}: {word(r)}" for r in rows],
              names=[r["glyph"] for r in rows], places=[place(r["glyph"], *(_dot(x, y, f"{x:g}, {y:g}", 6) for x, y in r["at"])) for r in rows if r.get("at")][:CANDIDATES],
              summary=f"{many(len(rows), 'glyph')} with fractional values ({', '.join(parts)})")


# ------------------------------------------------------------------ a designspace and its masters

@check(id="source.designspace", category="S", scope="package", context=projects,
       confirm=lambda vs: "; ".join(f"{many(len(d['axes']), 'axis').replace('axiss', 'axes')}, {many(len(d['masters']), 'master')}, {many(d['instances'], 'instance')}" for _, d in projects(vs)[:4]),
       title="The designspace adds up",
       classification="Source / Designspace / Axes, masters, instances",
       what="the axes are complete, a master stands at the default, masters and instances lie on the axes and their files are there",
       basis="designspace specification: a variable font needs a master at the default location; a place off the axis cannot be built.",
       fix="Correct the axis, the master or the instance in the designspace.", severity="high")
def designspace(views):
    for v, d in projects(views):
        for text in d["problems"][:30]:
            yield Hit(key=text, measured=text[:200], expected="a designspace that can be built", files=[v.rel], summary=f"{os.path.basename(d['path'])}: {text}")


@check(id="source.masters", category="S", scope="package", context=lambda views: any(d.get("lead") for _, d in projects(views)),
       confirm=lambda vs: "; ".join(f"{d['compared']} glyphs match in {many(len(d['masters']), 'master')}" for _, d in projects(vs)[:4] if d.get("lead")),
       title="Masters are compatible",
       classification="Source / Designspace / Compatibility",
       what="every glyph has the same contours, points, components and anchors in every master",
       basis="Only outlines of the same build can be interpolated. One point more in one master, and the glyph drops out of the variable font or stops the build.",
       fix="Compare the glyph between the masters: add or remove the point, put contours and components in the same order, set the same start point.", severity="high")
def masters(views):
    for v, d in projects(views):
        if not d.get("lead"):
            continue
        at = {m["name"]: m["path"] for m in d["masters"] if m["path"]}
        rels = lambda names: sorted({at[n] for n in names if n in at} | {v.rel})
        if d["differ"]:
            shown = [f"{glyph_label(v, n)} — {'; '.join(f'{m}: {what}' for m, what in found)}" for n, found in d["differ"].items()]
            yield Hit(key="glyphs do not match between masters", measured=f"{len(d['differ'])} of {d['compared']} glyphs", expected=f"the same build as in {d['lead']}", glyphs=shown,
                      names=list(d["differ"]), files=rels(m for found in d["differ"].values() for m, _ in found),
                      places=[place(n, note=f"{found[0][0]}: {found[0][1]}", file=v.rel) for n, found in list(d["differ"].items())[:CANDIDATES] if n in v.widths],
                      summary=f"{many(len(d['differ']), 'glyph')} cannot be interpolated: {some(d['differ'])}")
        if d["absent"]:
            shown = [f"{m}: {'without ' + some(gone, 30) if gone else ''}{'; ' if gone and extra else ''}{'more: ' + some(extra, 30) if extra else ''}" for m, (gone, extra) in d["absent"].items()]
            yield Hit(key="masters with different glyph sets", measured=some(shown, 3), expected=f"the glyphs of {d['lead']}", glyphs=shown, files=rels(d["absent"]), action="confirm",
                      severity="medium", summary=f"the glyph set differs from {d['lead']} in {some(d['absent'])}: a glyph that is not in the default master is left out of the variable font")
        if d["anchors"]:
            shown = [f"{n} — {'; '.join(f'{m}: ' + ', '.join(ks) for m, ks in found)}" for n, found in d["anchors"].items()]
            yield Hit(key="anchors differ between masters", measured=many(len(shown), "glyph"), expected="the same anchors", glyphs=shown, names=list(d["anchors"]), severity="medium",
                      files=rels(m for found in d["anchors"].values() for m, _ in found), summary=f"{many(len(shown), 'glyph')} with different anchors in the masters: {some(d['anchors'])}")


@check(id="source.interpolation", category="S", scope="package", context=lambda views: any(d.get("lead") for _, d in projects(views)),
       title="Masters interpolate cleanly",
       classification="Source / Designspace / Interpolation",
       what="fontTools varLib.interpolatable finds no swapped contours, turned start points, kinks or thinning between compatible masters",
       basis="Masters may match point for point and still give twisted or thin shapes in between.",
       fix="Look at the listed glyphs halfway between the masters; correct the order of contours, the start point or the handles.", severity="low", action="confirm")
def interpolation(views):
    by_rel = {v.rel: v for v in views if v.ok}
    for v, d in projects(views):
        if not d.get("lead"):
            continue
        full = [by_rel[m["path"]] for m in d["masters"] if m["path"] in by_rel and not m["layer"]]
        full = [v] + [x for x in dict.fromkeys(full) if x is not v]
        if len(full) < 2:
            continue
        drawn = set(v.source["composites"])
        fit = [n for n in v.glyph_order if n not in d["differ"] and n not in drawn and all(n in x.widths for x in full)]
        glyphs = fit if len(fit) <= INTERPOLATION_SAMPLE else fit[::len(fit) // INTERPOLATION_SAMPLE + 1]
        if not glyphs:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for k, x in enumerate(full):  # under names that do not look like a source: interpolatable goes by the extension
                paths.append(os.path.join(tmp, f"{k}.otf"))
                shutil.copyfile(x.path, paths[-1])
            problems = interpolation_problems(paths, glyphs)
        for x in full:
            x.release()
        if problems:
            kinds = Counter(t for ps in problems.values() for t in {p["type"] for p in ps})
            said = {g: ", ".join(sorted({p["type"] for p in ps})).replace("_", " ") for g, ps in sorted(problems.items())}
            sampled = f" ({len(glyphs)} of {len(fit)} checked)" if len(glyphs) < len(fit) else ""
            yield Hit(key="interpolation warnings between masters", measured=f"{many(len(said), 'glyph')}{sampled}: " + ", ".join(f"{t.replace('_', ' ')} {n}" for t, n in sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0]))),
                      expected="none", glyphs=[f"{glyph_label(v, g)}: {t}" for g, t in said.items()], names=list(said), files=[x.rel for x in full],
                      places=[place(g, note=t, file=v.rel) for g, t in list(said.items())[:CANDIDATES]],
                      summary=f"{many(len(said), 'glyph')} may twist or thin out between the masters")
