"""Test sources made by code: a clean UFO and a clean designspace, and broken copies of them.

Written by hand, file by file, so that the reader is tested against the format and not against a library's idea of it.
"""

import os
import plistlib
import zipfile

import fontkit as fk

ACUTE = 0x301
MARKED = tuple(map(ord, "AEIOUaeiou"))
COMPOSED = {0xC1: 0x41, 0xC9: 0x45, 0xD3: 0x4F, 0xE1: 0x61, 0xE9: 0x65, 0xF3: 0x6F}
FEA = "feature ss01 {\n  sub uni0041 by uni0041.ss01;\n} ss01;\n"


def rect(left=50, bottom=0, right=550, top=fk.CAP, kind="line"):
    """Counterclockwise, as PostScript outlines are drawn."""
    return [(left, bottom, kind), (right, bottom, kind), (right, top, kind), (left, top, kind)]


def glyphs(left=50, right=550, chars=None):
    """name -> {width, unicodes, contours, components, anchors}: the Western set as boxes, accents as components, one alternate."""
    out = {".notdef": dict(width=fk.WIDTH, contours=[rect(left, 0, right)])}
    for cp in sorted(set(chars or fk.western()) | {ACUTE}):
        g = out[fk.gname(cp)] = dict(width=fk.SPACE if cp in fk.BLANK else fk.WIDTH, unicodes=[cp])
        if cp == ACUTE:
            g.update(width=0, contours=[rect(-60, 720, 60, 790)], anchors=[("_top", 0, 700), ("top", 0, 800)])
        elif cp in COMPOSED:
            g["components"] = [(fk.gname(COMPOSED[cp]), {}), (fk.gname(ACUTE), {"xOffset": 300, "yOffset": -10 if cp < 0xE0 else -200})]
        elif cp not in fk.BLANK:
            aside = (fk.WIDTH - fk.advance_of(cp)) // 2  # every letter of a source is as wide as a capital
            g["contours"] = [rect(left, 0, right, fk.height(cp))] + [rect(l + aside, b, r + aside, t) for l, b, r, t in fk.accents(cp)]
            if cp in MARKED:
                g["anchors"] = [("top", 300, fk.height(cp))]
    out["uni0041.ss01"] = dict(width=fk.WIDTH, contours=[rect(left, 0, right)])
    return out


def glif(name, g, version=3):
    num = lambda v: f"{v:g}"
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', f'<glyph name="{name}" format="{2 if version == 3 else 1}">', f'  <advance width="{num(g.get("width", 0))}"/>']
    lines += [f'  <unicode hex="{cp:04X}"/>' for cp in g.get("unicodes", [])]
    if version == 3:
        lines += [f'  <anchor x="{num(x)}" y="{num(y)}" name="{n}"/>' for n, x, y in g.get("anchors", [])]
    lines.append("  <outline>")
    for contour in g.get("contours", []):
        lines += ["    <contour>"] + [f'      <point x="{num(x)}" y="{num(y)}"' + (f' type="{kind}"' if kind else "") + "/>" for x, y, kind in contour] + ["    </contour>"]
    for base, shift in g.get("components", []):
        lines.append(f'    <component base="{base}"' + "".join(f' {k}="{num(v)}"' for k, v in shift.items()) + "/>")
    if version == 2:
        lines += [f'    <contour><point x="{num(x)}" y="{num(y)}" type="move" name="{n}"/></contour>' for n, x, y in g.get("anchors", [])]
    return "\n".join(lines + ["  </outline>", "</glyph>"]) + "\n"


def ufo(path, style="Regular", family="Test Source", *, change=None, info=None, lib=None, groups=None, kerning=None, fea=FEA, version=3, files=None, **drawing):
    """Write one source. `change` gets the glyphs before they are written; `files` replaces files (None deletes one)."""
    gs = glyphs(**drawing)
    if change:
        change(gs)
    facts = dict(familyName=family, styleName=style, unitsPerEm=fk.UPM, ascender=fk.ASC, descender=fk.DESC, xHeight=fk.XH, capHeight=fk.CAP)
    facts.update(info or {})
    names = {n: f"{i:04d}.glif" for i, n in enumerate(gs)}
    plist = lambda v: plistlib.dumps(v)
    out = {
        "metainfo.plist": plist({"creator": "test", "formatVersion": version}),
        "fontinfo.plist": plist({k: v for k, v in facts.items() if v is not None}),
        "lib.plist": plist(dict({"public.glyphOrder": list(gs)}, **(lib or {}))),
        "groups.plist": plist({"public.kern1.O": ["uni004F", "uni0051"], "public.kern2.V": ["uni0056", "uni0057"]} if groups is None else groups),
        "kerning.plist": plist({"public.kern1.O": {"public.kern2.V": -20}, "uni0041": {"public.kern2.V": -60, "uni0054": -50}} if kerning is None else kerning),
        "glyphs/contents.plist": plist(names),
        **{f"glyphs/{names[n]}": glif(n, g, version).encode() for n, g in gs.items()},
    }
    if version == 3:
        out["layercontents.plist"] = plist([["public.default", "glyphs"]])
    if fea is not None:
        out["features.fea"] = fea.encode()
    for name, data in (files or {}).items():
        out[name] = data
    for name, data in out.items():
        if data is None:
            continue
        full = os.path.join(path, *name.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(data)
    return path


DESIGNSPACE = """<?xml version="1.0" encoding="UTF-8"?>
<designspace format="4.1">
  <axes><axis tag="wght" name="Weight" minimum="400" maximum="700" default="{default}"/></axes>
  <sources>
    <source filename="masters/TestSource-Regular.ufo" name="r" familyname="Test Source" stylename="Regular"><location><dimension name="Weight" xvalue="400"/></location></source>
    <source filename="masters/TestSource-Bold.ufo" name="b" familyname="Test Source" stylename="Bold"><location><dimension name="Weight" xvalue="700"/></location></source>
  </sources>
  <instances>
    <instance name="m" familyname="Test Source" stylename="Medium"><location><dimension name="Weight" xvalue="{instance}"/></location></instance>
  </instances>
</designspace>
"""


def project(folder, bold=None, default=400, instance=500, regular=None):
    """A designspace with two masters: Sources/TestSource.designspace and Sources/masters/."""
    home = os.path.join(folder, "Sources")
    ufo(os.path.join(home, "masters", "TestSource-Regular.ufo"), "Regular", **(regular or {}))
    ufo(os.path.join(home, "masters", "TestSource-Bold.ufo"), "Bold", **dict(dict(left=30, right=570), **(bold or {})))
    with open(os.path.join(home, "TestSource.designspace"), "w", encoding="utf-8") as fh:
        fh.write(DESIGNSPACE.format(default=default, instance=instance))
    return home


def zipped(folder, path, keep_top=True):
    """The folder as an archive, with its own name inside or without it (as Safari hands a package over)."""
    top = os.path.dirname(folder) if keep_top else folder
    with zipfile.ZipFile(path, "w") as z:
        for root, _, files in os.walk(folder):
            for fn in files:
                full = os.path.join(root, fn)
                z.write(full, os.path.relpath(full, top))
    return path
