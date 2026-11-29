---
id: outline.overlap_leftovers
title: No leftovers of overlap removal
summary: No two-point contours, thin three-point contours or spikes — lines that turn back along their own path.
category: C
level: designer
severity: low
action: confirm
applies: Fonts with TrueType or CFF outlines.
related: outline.zero_length, outline.direction, vf.interpolation
sources:
  - Glyphs handbook, removing overlaps | https://handbook.glyphsapp.com/
---

## What it checks

When overlapping shapes are merged, the tool can leave a contour that covers no area: two points joined by a line that goes there and back, a triangle so thin that it is a sliver, or a point where a line runs out and returns along itself (a spike). They are invisible in the page but are real points in the font.

## Why it matters

They draw nothing, but they add points, can confuse hinting and rasterizers, and in a variable font they break the match between masters: one master has the leftover and another does not, so the glyph fails to interpolate or the instance outlines differ from the static font. For a printed or displayed result this is usually harmless, so the finding asks for confirmation.

## How it is checked

Each contour is read segment by segment. Reported: a contour of three straight lines whose smallest height is under 2 units, and a point where two straight segments meet at an angle of less than 2° (the line turns back on itself). Curves are not examined. Glyphs are listed with the number of such contours.

If more than 40 % of the glyphs are flagged, the drawing is built that way (a texture, a stencil); one Harmless finding replaces the list.

## When it does not apply

Never: the check runs on every font with outlines and passes when nothing retraces itself.

## How to fix

Remove the leftover contours or points in the source after overlap removal. In Glyphs: Remove Overlap, then Paths > Tidy Up Paths. Check the glyph in every master of a variable font.

## Example

| Glyph | Finding | |
|---|---|---|
| H | none | good |
| 菵 (U+83F5) | a two-point contour in the variable font only | confirm: remove it so the instances match the statics |
