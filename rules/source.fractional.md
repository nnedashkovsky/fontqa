---
id: source.fractional
title: Values on whole units
summary: Points, handles, anchors, component shifts and widths are whole numbers.
category: S
level: designer
severity: low
action: confirm
applies: UFO 2 and UFO 3 sources, alone, in an archive or as masters of a designspace. Not finished fonts.
related: outline.fractional, outline.extrema
---

## What it checks

Values that are not on a whole unit, in every exported glyph: points and handles, anchors, shifts of components, advance widths.

## Why it matters

The compiler rounds every value by itself. Two stems of the same width may then differ by a unit, a symmetric shape stops being symmetric, a smooth point gets a kink. In several masters each is rounded its own way.

## How it is checked

The numbers in the `.glif` files as they are. The finding counts what is off per glyph, and the figure marks the points.

## When it does not apply

Finished fonts: a TrueType font holds whole units only, and fractions in a CFF font have a check of their own.

## How to fix

Round the values in the editor and look at the result; rounding moves points by up to half a unit. Leave fractions while you are still drawing: they matter at the export.

## Example

| Value | |
|---|---|
| point 120, 480 | good |
| point 120.4, 480 | a question: is it meant? |
| width 600.5 | a question: the text line rounds it |
