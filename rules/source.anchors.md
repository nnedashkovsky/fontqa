---
id: source.anchors
title: Anchors of marks and letters fit together
summary: What a mark attaches with is offered by some letter, and named once in a glyph.
category: S
level: designer
severity: medium
action: fix
applies: UFO 2 and UFO 3 sources, alone, in an archive or as masters of a designspace. Not finished fonts.
related: layout.marks, source.features
---

## What it checks

- two anchors **of one name** in a glyph;
- marks whose anchor (`_top`) **no letter offers** (`top`);
- letters with anchors that the compiler **leaves out**, because `public.openTypeCategories` does not call them `base`.

## Why it matters

Accents are placed by the `mark` feature, and it is made from the anchors. If the names do not fit, the accent stands beside the letter instead of on it.

## How it is checked

The anchors of all exported glyphs. Names with `#` are notes some editors keep and are left out. Anchors kept the UFO 2 way, as a contour of one named point, count too.

## When it does not apply

Finished fonts and sources without anchors.

## How to fix

Name the anchors alike: `top` on letters, `_top` on marks. Delete the spare one of two.

## Example

| Letter | Mark | |
|---|---|---|
| `top` | `_top` | good |
| `top` | `_above` | bad: nothing attaches |
| `top`, `top` | `_top` | bad: which one? |
