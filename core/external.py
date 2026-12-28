"""Known behaviour of systems and applications that a font cannot change (E-01, E-02…).

A report that lists these separately keeps them from being read as faults: RT's reports have the same class,
"External Factor". Each entry names where it happens and what is seen; it appears only when the delivery has
what triggers it. The catalog grows from what people observe (see docs/install-matrix.md for the method).
"""


def _variable(views):
    return [v for v in views if v.ok and v.facts.get("variation")]


def _twice(v):
    var = v.facts["variation"]
    default = {a["tag"]: a["default"] for a in var.get("axes", [])}
    return any(i.get("coordinates") == default for i in var.get("instances", [])) and len(var.get("instances", [])) > 0


def _elided(v):
    var = v.facts["variation"]
    return "STAT" in var.get("tables", []) and any(i["name"].endswith(" Regular") for i in var.get("instances", []))


CATALOG = [
    {"key": "office-mac-twice", "environment": "macOS, Word / PowerPoint for Mac",
     "title": "A named instance at the default coordinates is listed twice",
     "text": "Office for Mac lists a named instance that sits at the default coordinates separately from the default one, "
             "so the style appears twice and both are written to the document under the same name. Windows shows it once.",
     "when": lambda views: [v for v in _variable(views) if _twice(v)]},
    {"key": "regular-elided", "environment": "Windows (Settings, Notepad, Office), Office for Mac",
     "title": "'Regular' is left out of an instance name",
     "text": "Where STAT marks Regular as elidable, instances such as 'Dark Regular' are shown as 'Dark'. macOS Font Book "
             "and TextEdit do not leave it out. No harm: the display follows STAT.",
     "when": lambda views: [v for v in _variable(views) if _elided(v)]},
    {"key": "synthetic-bold", "environment": "Windows and macOS, Word / PowerPoint",
     "title": "Bold applied to an ExtraBold or Black style does not embolden it",
     "text": "Whether an application adds synthetic bold depends on RIBBI linking, usWeightClass, the Bold flag and the "
             "application itself; in a family with many weights it usually does not for the heaviest ones, while italic may be synthesized.",
     "when": lambda views: [v for v in views if v.ok and not v.variable and (v.style.get("weight_class") or 0) >= 800]},
]


def detect(views):
    """[{id, title, environment, text, files}] for the entries the delivery triggers."""
    out = []
    for entry in CATALOG:
        hit = entry["when"](views)
        if hit:
            out.append({"id": f"E-{len(out) + 1:02d}", "title": entry["title"], "environment": entry["environment"],
                        "text": entry["text"], "files": sorted({v.rel for v in hit})[:50], "file_count": len({v.rel for v in hit})})
    return out


def not_verified(level, preset, only_partial, options):
    """What this report does not cover, whatever the checks found."""
    out = ["Design intent and the quality of the drawing: a finding is a fact about the file, not a verdict on the design.",
           "Rendering in applications and operating systems: names, menus and symptoms are predicted from the tables, "
           "not observed. The checklist in menus.html is for installing the fonts and looking.",
           "Conflicts with fonts already installed on a computer, and font caches."]
    if options.get("sources"):
        out.append("What the compiler makes of a source: names, tables, hinting, overlaps and installation are in the built font only. "
                   "Kerning and marks were compiled here for the check; your export may order or name them otherwise.")
    if level == "designer":
        out.append("File and name tables: the Designer level runs the drawing checks only; switch to Engineer for the rest.")
    if only_partial:
        out.append("Checks outside the selection (preset or chosen checks).")
    if not options.get("fontbakery"):
        out.append("Font Bakery was not run.")
    return out
