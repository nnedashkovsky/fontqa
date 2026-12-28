---
id: glyphs.bearings
title: Stored side bearings match the outlines
summary: In TrueType fonts the left side bearing in hmtx is the leftmost point of the glyph.
category: C
level: engineer
severity: medium
action: fix
applies: Static TrueType fonts.
related: glyphs.zero_width, vf.var_tables
sources:
  - OpenType spec, hmtx table | https://learn.microsoft.com/en-us/typography/opentype/spec/hmtx
  - OpenType spec, head table: flags, bit 1 | https://learn.microsoft.com/en-us/typography/opentype/spec/head
---

## What it checks

A TrueType font stores the left side bearing of every glyph in `hmtx`, although it can be read from the outline. The check compares the two.

## Why it matters

Renderers place a TrueType glyph by the stored number: the outline is moved so that its left edge stands where `hmtx` says. When the two differ by 20 units, the glyph is drawn 20 units to the side of its place, in some programs and not in others. Font editors write the number anew at every export; a script that shifts outlines in a finished font may forget it.

## How it is checked

1. For every glyph with an outline, the left side bearing in `hmtx` is compared with `xMin` of the outline; one unit is allowed for rounding.
2. Composite glyphs that take their metrics from a component (`USE_MY_METRICS`) are left out.
3. Bit 1 of `head.flags` promises that the two are equal. If the promise is broken, it is a Fix. Without the promise a difference is allowed, so the finding is a question, and only when at most 5 % of the glyphs differ.

## When it does not apply

CFF fonts, variable fonts (their bearings move with the axes) and sources.

## How to fix

Export the font again. In a script, recalculate the bearings after moving outlines: in fontTools, `glyph.recalcBounds(glyf)` and `hmtx[name] = (width, glyph.xMin)`.

## Example

| Glyph | hmtx | Outline | |
|---|---|---|---|
| `R` | 72 | 72 | good |
| `R` | 92 | 72 | bad: drawn 20 units to the right |
