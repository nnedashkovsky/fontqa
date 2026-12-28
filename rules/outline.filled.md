---
id: outline.filled
title: Counters are white, strokes are whole
summary: No counter is black because its contour runs the wrong way, and no stroke has a white gap where contours cross.
category: C
level: designer
severity: high
action: fix
applies: All fonts and sources.
related: outline.direction, outline.overlaps, outline.stray
sources:
  - OpenType spec, glyf table: contours and the nonzero winding rule | https://learn.microsoft.com/en-us/typography/opentype/spec/glyf
---

## What it checks

Two things that change the letter you see:

- a **counter that is filled in**: the inner contour runs the same way as the outer one, so the hole is black;
- a **white gap in a stroke**: two parts overlap, but their contours run opposite ways, and the overlap is cut out.

## Why it matters

A font is filled by the nonzero rule: contours that run one way add up, contours that run opposite ways cancel each other. The direction of a contour, not its place, decides whether it is black or white. One reversed contour turns the ring of `Å` into a dot.

In the editor the glyph may look right, because editors correct the preview, so the mistake shows up in the exported font only.

## How it is checked

1. Every contour is turned into a polygon and gets a winding number: how many times the other contours go around it.
2. A contour that lies in the black of another one, runs the same way and stands clear of its edge (more than 4 units of 1000, and larger than a speck) is a filled counter. Contours that touch the edge or coincide with it belong to [No contour is there for nothing](https://nnedashkovsky.github.io/fontqa/rules/#outline.stray).
3. Where two contours cross, the points around the crossing are tested: black on both sides and white in the overlap is a gap.
4. In a variable font the same is looked at at both ends of every axis; a counter counts as filled only when it is filled everywhere.

Very large fonts are looked at in samples: the European part and every n-th glyph of the rest.

## When it does not apply

Glyphs with more than 40 contours are taken for patterns or pictures and left out.

## How to fix

Correct the direction of the contours in the source (Glyphs: *Path > Correct Path Direction*, for all masters) and look at the glyph. If the direction is right in the source, check what the export does with overlaps.

## Example

| Glyph | |
|---|---|
| `Å`: outer ring clockwise, inner ring counterclockwise | good |
| `Å`: both rings clockwise | bad: the ring is a dot |
