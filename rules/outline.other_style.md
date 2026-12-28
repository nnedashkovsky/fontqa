---
id: outline.other_style
title: No glyph left over from another style
summary: No letter has exactly the outline it has in another weight, or in the upright.
category: C
level: designer
severity: medium
action: fix
applies: Families with two or more static styles.
related: charset.family_same, layout.kern_family, widths.near_equal
sources:
  - OpenType spec, OS/2 table: usWeightClass | https://learn.microsoft.com/en-us/typography/opentype/spec/os2#usweightclass
---

## What it checks

Letters, figures and common signs whose outline is the same, point for point, in two weights of a family, or in the upright and the italic.

## Why it matters

A glyph that was not interpolated, or was pasted from the neighbouring master and forgotten, keeps the old weight. In the Bold it looks thin, in the Light heavy, and in the italic it stands upright. In a list of glyphs it is hard to see; in a line of text it is a spot.

## How it is checked

1. The styles of a family are lined up by slope and width, from light to heavy. Every weight is compared with every other one, and each upright with the italic of the same weight.
2. A number is made from the points of each outline. Equal numbers mean equal outlines.
3. Compared are letters, figures and the signs that get heavier with the letters (`& @ € $ £ ¥ ? ! %`). Between the upright and the italic only letters and figures.
4. A few alike: the glyphs are listed. More than 15 % alike: part of the set does not change between these styles, noted as Harmless. More than 90 %: the two files are one style.
5. When only signs of formulas and old encodings are alike (`π µ Ω ∂ ℓ § ¶ ©` …), it is a question: many families draw them once for all weights.

## When it does not apply

Variable fonts are looked at by [Every letter takes part in the axes](https://nnedashkovsky.github.io/fontqa/rules/#vf.frozen). In fonts with more than 3,000 characters of a CFF font the European part is compared.

## How to fix

Draw or interpolate the listed glyphs for the style they are in. If a master holds a copy on purpose, tell your colleagues in the project notes.

## Example

| Glyph | Regular | Bold | |
|---|---|---|---|
| `n` | stem 80 | stem 140 | good |
| `@` | stem 60 | stem 60, the same points | bad: thin in a bold line |
