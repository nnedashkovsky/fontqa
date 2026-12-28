"""Where a finding is felt, and which findings have one cause.

Action and severity say how bad a finding is; the track says for whom. A wrong accent is seen by every reader, a missing
licence URL by a shop's form: listed together, the second hides the first. The report shows the tracks in this order and
keeps the last one folded.
"""

TRACKS = {
    "text": ("Text and drawing", "What a reader or a designer sees on the page."),
    "menu": ("Menus and installation", "Whether the font installs, and how its styles are named and linked."),
    "release": ("Release details", "Fields, extra tables and packaging. The text looks the same without them; "
                "a shop or a client may ask for them."),
}
ORDER = {t: i for i, t in enumerate(TRACKS)}

# check id (or its prefix with a dot) -> (track, the cause it belongs to); the longest match wins
_MAP = {
    "charset.": ("text", "Characters"), "charset.store_minimum": ("release", "Delivery"),
    "glyphs.": ("text", "Characters"), "glyphs.mark_widths": ("text", "Accents"), "glyphs.accents": ("text", "Accents"), "layout.marks": ("text", "Accents"), "layout.anchors": ("text", "Accents"),
    "glyphs.tabular": ("text", "Widths"), "glyphs.zero_width": ("text", "Widths"), "glyphs.bearings": ("text", "Widths"), "glyphs.sign_widths": ("text", "Widths"), "widths.": ("text", "Widths"), "glyphs.spaces": ("text", "Widths"),
    "layout.": ("text", "OpenType features"), "layout.kern_shadowed": ("text", "Kerning"), "layout.kern_family": ("text", "Kerning"),
    "layout.legacy_kern": ("release", "Older applications"), "layout.aalt": ("release", "Older applications"),
    "outline.": ("text", "Outlines"),
    "metrics.": ("text", "Vertical metrics"), "metrics.x_cap_height": ("release", "Table values"),
    "lineage.": ("text", "Copies of one style"),
    "source.": ("text", "Source"), "source.designspace": ("text", "Masters"), "source.masters": ("text", "Masters"), "source.interpolation": ("text", "Masters"),
    "vf.": ("menu", "Variable font"), "vf.interpolation": ("text", "Variable font"), "vf.frozen": ("text", "Variable font"), "vf.vs_static": ("text", "Variable font"),
    "vf.var_tables": ("release", "Table values"),
    "names.": ("menu", "Names"), "names.version": ("release", "Names and credits"),
    "names.family_consistent": ("release", "Names and credits"), "names.full_name": ("release", "Names and credits"),
    "names.full_name_matches": ("menu", "Names"), "names.mac_mirror": ("release", "Older applications"),
    "names.wws": ("release", "Older applications"),
    "os2.weight_class": ("menu", "Style linking"), "os2.width_class": ("menu", "Style linking"), "names.ribbi": ("menu", "Style linking"),
    "os2.": ("release", "Table values"), "post.": ("release", "Table values"), "post.italic": ("menu", "Style linking"), "tables.": ("release", "Table values"),
    "file.": ("menu", "Installation"), "sfnt.": ("menu", "Installation"), "head.": ("menu", "Installation"),
    "maxp.": ("menu", "Installation"), "cmap.": ("menu", "Installation"), "sfnt.checksums": ("release", "Table values"),
    "external.ots": ("menu", "Installation"), "external.": ("release", "Other tools"),
    "release.": ("release", "Delivery"), "release.passport": ("release", "Names and credits"),
}


def of(check_id):
    """(track, cause) of a check."""
    best = max((k for k in _MAP if check_id == k or (k.endswith(".") and check_id.startswith(k))), key=len, default=None)
    if best is None:
        raise KeyError(f"core/tracks.py does not place {check_id}")
    return _MAP[best]
