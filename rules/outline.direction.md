---
id: outline.direction
title: Outer contours run clockwise
summary: In TrueType outlines every outer contour runs clockwise, so the filled side is on the right.
category: C
level: designer
severity: low
action: confirm
applies: Fonts with TrueType outlines (glyf).
related: outline.filled, outline.zero_length, outline.overlap_leftovers
sources:
  - OpenType spec, TrueType fundamentals (digitizing a design, outlines) | https://learn.microsoft.com/en-us/typography/opentype/spec/ttch01
  - Glyphs handbook, correcting path direction | https://handbook.glyphsapp.com/
---

## What it checks

A glyph is drawn by contours. In a TrueType font the outer contour of a letter runs **clockwise**, and a hole (the counter of "o") runs the other way. The filled area is then always on the right of the direction of travel.

## Why it matters

Modern rasterizers fill by the nonzero rule and draw a reversed contour correctly in most cases. Hinting, overlap removal, variable-font interpolation and some renderers still rely on the convention, and a reversed outer contour can show up as a glyph that fills the wrong side, a missing counter or a wrong stroke after editing. The letter you see is right, so the finding is a question. A contour whose direction changes what you see, a counter that is black, is a Fix of [Counters are white, strokes are whole](https://nnedashkovsky.github.io/fontqa/rules/#outline.filled).

## How it is checked

For every glyph the contours are flattened to polygons. A contour that lies inside no other contour of the glyph is an **outer** contour; if it runs counterclockwise it is reported with the glyph. Composite glyphs have no contours of their own and are checked in their components. CFF outlines are not checked: PostScript fonts use the opposite convention and the check is meant for TrueType.

If more than 40 % of the glyphs are reversed, the font was built that way as a whole and one Harmless finding replaces the list.

## When it does not apply

- CFF and CFF2 outlines.

## How to fix

Reverse the direction of the listed glyphs' outer contours in the source. In Glyphs: select the glyph and use Paths > Correct Path Direction; check variable fonts in every master, because the masters must keep the same direction.

## Example

| Glyph | Outer contour | |
|---|---|---|
| H | clockwise | good |
| 、 (U+3001) | counterclockwise | worth a look: Correct Path Direction in the source |
