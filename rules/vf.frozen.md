---
id: vf.frozen
title: Every letter takes part in the axes
summary: Along an axis that changes nearly all letters, none keeps one outline from end to end.
category: G
level: designer
severity: medium
action: fix
applies: Variable fonts.
related: outline.other_style, vf.interpolation
sources:
  - OpenType spec, gvar table | https://learn.microsoft.com/en-us/typography/opentype/spec/gvar
---

## What it checks

Letters, figures and common signs of a variable font whose outline is the same at both ends of an axis, while the others change.

## Why it matters

A glyph that exists in one master only, or was copied into the others without being redrawn, stays Regular in the Black. In the font editor each master looks fine; in a bold line one sign is thin.

## How it is checked

1. For every axis, letters, figures and the signs that get heavier with them are looked at.
2. In TrueType fonts the deltas of a glyph and of its components are read: when none of them moves a point along this axis, the outline does not change. A change of the width alone does not count. In CFF2 fonts the outlines at both ends are compared.
3. Up to 15 % of such glyphs are reported. More means that the axis is made for part of the set (a grade, an ink trap, one script).
4. When only signs of formulas and old encodings stand still (`π µ Ω ∂ ℓ § ¶` …), it is a question.

## When it does not apply

Static fonts: [No glyph left over from another style](https://nnedashkovsky.github.io/fontqa/rules/#outline.other_style) does the same between files.

## How to fix

Draw the glyph in the masters where it was copied. When it is meant to stay as it is, say so in the project notes.

## Example

| Glyph | wght 400 | wght 900 | |
|---|---|---|---|
| `n` | stem 80 | stem 190 | good |
| `@` | stem 60 | stem 60 | bad: thin in the Black |
