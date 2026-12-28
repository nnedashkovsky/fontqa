---
id: outline.overlaps
title: Overlaps are removed
summary: In a static font no contour crosses another one or itself.
category: C
level: designer
severity: low
action: fix
applies: Static fonts. Sources and variable fonts are drawn with overlaps on purpose.
related: outline.filled, outline.stray, outline.overlap_leftovers
sources:
  - OpenType spec, glyf table: OVERLAP_SIMPLE | https://learn.microsoft.com/en-us/typography/opentype/spec/glyf
---

## What it checks

Contours that cross each other, or cross themselves, in a font without axes.

## Why it matters

Overlapping parts are a good way to draw and a poor way to deliver. As soon as text is turned into outlines, stroked, cut or engraved, the hidden lines show up inside the letters. Some renderers also leave lighter seams where the edges cross.

A whole family with overlaps usually means one missed checkbox at export. Two or three glyphs with overlaps in a clean family are the ones the export could not merge.

## How it is checked

1. Contours are compared as polygons, 16 points on every curve. Only a real crossing counts: an edge has to go more than 0.6 units past the other one. Contours that touch or share an edge are fine.
2. The finding is *medium* when more than 20 glyphs and more than 5 % of the font have overlaps, *low* otherwise.
3. TrueType can mark a glyph as overlapping on purpose (`OVERLAP_SIMPLE`). When all of the listed glyphs carry the mark, the finding is a question.

## When it does not apply

Variable fonts and font sources. Glyphs with more than 40 contours are taken for patterns or pictures.

## How to fix

Export again with overlaps removed (Glyphs: *Remove Overlap* in the export dialog; fontmake does it by default for static fonts). If they are removed and some glyphs are still listed, the parts cross by a few units only: merge them by hand in the source.

## Example

| Glyph | |
|---|---|
| `К`: one contour | good |
| `К`: a stem and two diagonals that cross | bad in a static font: lines inside the letter once it is outlined |
