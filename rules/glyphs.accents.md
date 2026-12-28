---
id: glyphs.accents
title: Accents are whole and in their place
summary: The accent of every letter has all its parts and stands where the other styles of the family have it.
category: C
level: designer
severity: medium
action: fix
applies: Fonts and sources with accented letters.
related: glyphs.mixed_up, layout.anchors, glyphs.script_twins
sources:
  - Glyphs, Diacritics | https://glyphsapp.com/learn/diacritics
  - Unicode Normalization Forms | https://www.unicode.org/reports/tr15/
---

## What it checks

Two slips that happen to one letter at a time:

- an accent with **a part missing**: `ё` with one dot, a ring without its counter;
- an accent **out of place**: the acute of `é` stands 60 units aside in the Bold and in the middle everywhere else.

## Why it matters

An accent is drawn once and set over some hundred letters, so nobody looks at each of them. A broken `ő` is found by a Hungarian reader, in print.

## How it is checked

1. Letters of Latin, Cyrillic and Greek with one accent above are taken apart: what remains of `é` when the outline of `e` is taken away is the accent. A letter that has grown together with its accent cannot be taken apart and is left out.
2. **Parts**: when an accent has one number of contours over at least three quarters of its letters, the others are reported.
3. **Place**: every letter has a middle of its own and every accent a height. Both are worked out from all letters of the font; what is left over is the slip of one letter. The slant of an italic is taken out.
4. In a family of three styles or more, a letter is reported when its accent is more than 25 thousandths of the em away from the place that at least two thirds of the styles agree on. From 40 on it is a Fix, below that a question.
5. One font alone is judged by its own accents: when nine letters in ten have the accent within 10 of its place, the ones more than 40 away are reported.

## When it does not apply

The caron of `ď ľ ť`, which is an apostrophe beside the letter. The height of the Cyrillic breve in `й ў` of a single font, which may be another breve than the Latin one. Accents laid out of many pieces. What several styles of a family have is a decision and is not reported.

## How to fix

In the source, make the letter of components again and let the anchors place the accent (Glyphs: Glyph > Create Composite). If the letter was drawn by hand on purpose, move the accent to where the neighbouring styles have it.

## Example

| Letter | Regular | Medium | Bold | |
|---|---|---|---|---|
| `é` | 2 right of the middle | 1 right | 3 right | good |
| `é` | 2 right of the middle | 1 right | 62 right | bad: moved in the Bold |
