"""Check registry: what a check is, what it returns, how files are grouped.

A check is a generator function plus metadata. The metadata is what the report
prints around a finding — category, classification, basis, fix direction, the
symptoms users would see — so a check author writes it once, next to the code,
in English (the report language).

Scopes decide what the function receives:
  file     one FontView                     (names, metrics of a single font)
  outline  one FontView per distinct outline table (App/Desktop/Web copies of
           one style share outlines; the finding still lists every copy)
  family   a list of FontViews of one family in one lineage (consistency)
  package  every FontView of the delivery    (uniqueness across families)

A check yields Hit objects. Hits with the same check and `key` become one issue,
however many files they come from; that is how 48 files with one problem make
one row, as in RT's reports. Defaults for action, severity and judgment come
from the metadata; a hit may override them when one case is worse than another.
"""

import unicodedata
from dataclasses import dataclass, field
from typing import Callable, Optional

ACTIONS = ("fix", "confirm", "ok")
SEVERITIES = ("high", "medium", "low")
CATEGORIES = {
    "A": "Environment and installation",
    "C": "Character set, glyphs, widths",
    "D": "OpenType layout",
    "E": "Tool inspection",
    "F": "Table values and names",
    "G": "Variable fonts",
    "R": "Release readiness",
    "S": "Font sources",
}


class NotAsked(Exception):
    """Raised by a check that has nothing to go by in these files (one style alone cannot be compared). They count as not
    looked at instead of passed: a report must not say that something was measured when it was not."""


@dataclass
class Hit:
    key: str
    summary: str
    measured: object = None
    expected: object = None
    glyphs: list = field(default_factory=list)
    files: Optional[list] = None     # family/package checks name their files
    action: Optional[str] = None
    severity: Optional[str] = None
    judgment: Optional[str] = None
    places: list = field(default_factory=list)   # where on the glyph, worst first: figures.place(…), figures.row(…)
    names: list = field(default_factory=list)    # every glyph concerned, by its name in the font: the text to paste into Glyphs; a tuple stands together


@dataclass
class Check:
    id: str
    category: str
    title: str
    classification: str
    scope: str
    fn: Callable
    what: str
    basis: str
    fix: str
    action: str = "fix"
    severity: str = "medium"
    judgment: str = "×"
    symptoms: tuple = ()
    applies: Optional[Callable] = None
    profiles: tuple = ("release",)
    requires: tuple = ()             # context inputs without which the check is "not performed"
    context: Optional[Callable] = None  # all FontViews -> whether the question makes sense for this set of files at all
    raw: bool = False                # reads the file's bytes only, so it also runs on a file the font library cannot open
    confirm: Optional[Callable] = None  # list of FontViews that passed -> one line of what was measured (facts only)
    prepare: Optional[Callable] = None  # family checks: called with every FontView while it is open; what it measures stays cached on the view

    def applicable(self, view):
        return suits(self.id, view) and (view.ok or self.raw) and (self.applies is None or self.applies(view))

    @property
    def level(self):
        return "designer" if self.id in DESIGNER else "engineer"


# Checks a type designer runs: what concerns the drawing (core/levels.py).
# Everything else is file-level and runs at the engineer level only.
DESIGNER = frozenset({
    # a file that does not open concerns everyone
    "file.readable",
    # character set and family
    "charset.family_same", "charset.case_pairs", "charset.store_minimum", "charset.required", "charset.nearly_complete", "charset.languages_almost", "glyphs.empty_mapped", "glyphs.notdef",
    # outlines
    "outline.extrema", "outline.zero_length", "outline.fractional", "outline.direction", "outline.overlap_leftovers", "outline.filled", "outline.stray", "outline.overlaps", "outline.other_style",
    "outline.zones", "outline.near_straight",
    # metrics
    "glyphs.accents", "glyphs.brackets", "glyphs.script_twins", "glyphs.sign_widths", "glyphs.same_sign",
    "glyphs.spaces", "glyphs.tabular", "glyphs.mark_widths", "glyphs.canonical_twins", "glyphs.mixed_up", "glyphs.zero_width", "widths.near_equal",
    "metrics.x_cap_height", "metrics.win_clipping", "metrics.family_vertical",
    # kerning and OpenType features
    "layout.kern_shadowed", "layout.kern_family", "layout.unreachable", "layout.aalt", "layout.marks", "layout.features_family", "layout.alternates", "layout.ligatures", "layout.anchors",
    # variable fonts: the drawing side
    "vf.interpolation", "vf.vs_static", "vf.frozen",
    # sources: everything there is
    "source.files", "source.font_info", "source.features", "source.components", "source.unicodes", "source.kerning", "source.anchors",
    "source.open_contours", "source.fractional", "source.designspace", "source.masters", "source.interpolation",
})


# What can be asked of a source (UFO): the drawing, the character set, spacing, kerning and features. Names, tables, installation
# and packaging are the compiler's work, and there is nothing of them in a source yet. Overlaps belong in a source too.
SOURCE = ("file.readable", "source.", "charset.", "glyphs.", "widths.", "outline.direction", "outline.extrema", "outline.zero_length", "outline.filled", "outline.stray", "outline.other_style",
          "outline.zones", "outline.near_straight", "layout.anchors", "layout.kern_shadowed", "layout.kern_family", "layout.features_family", "layout.alternates", "layout.ligatures", "layout.marks", "layout.unreachable", "metrics.x_cap_height", "metrics.win_clipping", "metrics.family_vertical")


def suits(check_id, view):
    """Whether a check can be asked of this file at all: some are for sources only, most are for fonts."""
    if not view.is_source:
        return not check_id.startswith("source.")
    if not check_id.startswith(SOURCE):
        return False
    features = (view.source or {}).get("features") or {}
    if check_id == "layout.unreachable" and not features.get("own"):
        return False  # no feature code yet: every alternate would be a finding
    # features.fea did not compile: what the features do is unknown, and that finding stands for the rest
    return not (check_id in ("layout.unreachable", "layout.marks", "layout.anchors", "layout.alternates", "layout.ligatures", "layout.features_family", "layout.kern_family") and features.get("error"))


# Named selections of checks: id prefixes, run inside the chosen level. `all` runs everything the level has.
PRESETS = {
    "all": {"title": "Everything", "prefixes": None,
            "about": "every check of the chosen level"},
    "differences": {"title": "Differences between styles",
                    "prefixes": ["charset.family_same", "widths.near_equal", "outline.other_style", "outline.zones", "glyphs.same_sign", "glyphs.accents", "glyphs.sign_widths", "glyphs.script_twins",
                                 "layout.kern_family", "layout.features_family", "layout.anchors",
                                 "metrics.family_vertical", "names.family_consistent", "tables.family_same", "lineage.copies_agree", "vf.vs_static"],
                    "about": "checks that compare fonts with each other: character set, widths, drawings, alignment, accents and anchors, kerning, features, vertical metrics, "
                             "family-wide names, tables, copies in App/Desktop/Web, variable against static"},
    "install": {"title": "Installs in the operating system",
                "prefixes": ["file.", "sfnt.", "head.sane", "maxp.counts", "cmap.usable", "os2.fstype", "external.ots", "names.required", "names.postscript", "names.gdi_length", "names.mac_mirror",
                             "names.unique", "names.version"],
                "about": "the file is accepted and gets a usable name: sfnt header and directory, required tables, outline type, "
                         "head, glyph counts, cmap, checksums, embedding bits, OTS, required name records, PostScript name, "
                         "name length for Windows GDI, Windows and Mac names agree, unique names, version. Not the menu order, rendering "
                         "or conflicts with fonts already installed"},
    "names": {"title": "Names", "prefixes": ["names.", "tables.meta"], "about": "name table and family naming"},
    "tables": {"title": "Table values", "prefixes": ["os2.", "post.", "tables.hinting", "tables.family_same"],
               "about": "OS/2, post and hinting values"},
    "metrics": {"title": "Metrics", "prefixes": ["metrics."], "about": "vertical metrics and line spacing"},
    "glyphs": {"title": "Character set and glyphs", "prefixes": ["charset.", "glyphs.", "widths."],
               "about": "coverage, empty glyphs, letters mixed up, spaces, tabular figures, widths"},
    "outlines": {"title": "Outlines", "prefixes": ["outline."], "about": "filled counters, overlaps, stray contours, extremes, zero-length segments, coordinates"},
    "sources": {"title": "Font sources", "prefixes": ["source."],
                "about": "UFO and designspace: font info, features, kerning, components, anchors, open contours, coordinates off the grid, "
                         "and whether the masters fit together"},
    "layout": {"title": "OpenType layout", "prefixes": ["layout."], "about": "scripts, kerning, alternates, ligatures, marks"},
    "variable": {"title": "Variable fonts", "prefixes": ["vf."], "about": "instances, STAT, masters, against statics"},
    "lineage": {"title": "App / Desktop / Web copies", "prefixes": ["lineage."], "about": "copies of one style agree"},
    "release": {"title": "Release", "prefixes": ["release."], "about": "formats, file names, credits, version"},
    "validators": {"title": "Validators", "prefixes": ["external."], "about": "OTS and Font Bakery"},
}


def preset_prefixes(name):
    """Id prefixes of a preset (None = all). Unknown names raise, so a typo never runs a full check silently."""
    if name not in PRESETS:
        raise ValueError(f"unknown preset {name!r}; known: {', '.join(PRESETS)}")
    return PRESETS[name]["prefixes"]


def catalog(registry=None):
    """What the page needs to offer a choice of checks."""
    return [{"id": c.id, "title": c.title, "category": c.category, "level": c.level}
            for c in sorted(registry or REGISTRY, key=lambda c: (c.category, c.id))]


def in_level(check, level):
    """Engineer runs everything; designer runs the drawing checks."""
    return level != "designer" or check.level == "designer"


REGISTRY = []


def check(**meta):
    def register(fn):
        REGISTRY.append(Check(fn=fn, **meta))
        return fn
    return register


# ------------------------------------------------------------- predicates

def installable(v):
    """Fonts a user installs: names drive menus. Web fonts are loaded by CSS."""
    return v.lineage != "Web" and v.fmt in ("OTF", "TTF")


def sfnt(v):
    return v.fmt in ("OTF", "TTF", "WOFF", "WOFF2", "UFO")


def delivery(views):
    """A set of files prepared to be handed over (App/Desktop/Web folders, or desktop and web formats side by side),
    as opposed to a font or two dropped on the page while they are being drawn."""
    web = [v for v in views if v.fmt in ("WOFF", "WOFF2")]
    return any(v.lineage in ("App", "Desktop") for v in views) or bool(web and len(web) < len(views))


def static(v):
    return not v.variable


# ------------------------------------------------------------- grouping

def family_key(name):
    """The same for every spelling of a family name that differs in spaces, hyphens, capitals or characters nobody sees: a stray
    space takes a style out of the family in a font menu, not out of the comparison with its neighbours."""
    return "".join(c for c in name.casefold() if c not in "-_" and unicodedata.category(c)[0] not in "ZC") or name


def families(views):
    """Groups for consistency checks: same family name, same lineage, static vs VF, sources apart from fonts."""
    groups = {}
    for v in views:
        if v.ok:
            groups.setdefault((family_key(v.family), v.lineage or "", v.variable, v.is_source), []).append(v)
    return [g for _, g in sorted(groups.items(), key=lambda kv: kv[0])]


def files_of(views):
    return [v.rel for v in views]


def load_all():
    """Import the check modules (registration happens on import)."""
    from . import names, metrics, charset, outline, layout, external, release, variable, lineage, install, source, siblings, contours, glyphs, likeness  # noqa: F401
    # registration order depends on which module was imported first (core.inspection imports
    # charset on its own); sort, so the terminal and the browser list the checks the same way
    REGISTRY.sort(key=lambda c: (c.category, c.id))
    unknown = DESIGNER - {c.id for c in REGISTRY}
    assert not unknown, f"DESIGNER lists unknown checks: {sorted(unknown)}"
    return REGISTRY
