---
id: glyphs.mixed_up
title: Letters are not mistaken for each other
summary: No accented letter has the drawing of another one, and no glyph is named after another character than the one that leads to it.
category: C
level: designer
severity: high
action: fix
applies: All fonts and sources.
related: glyphs.canonical_twins, glyphs.empty_mapped
sources:
  - Unicode Normalization Forms | https://www.unicode.org/reports/tr15/
  - Adobe Glyph List | https://github.com/adobe-type-tools/agl-aglfn
---

## What it checks

Three ways to get a wrong letter into every text:

- an accented letter drawn with the accent of its neighbour (`è` with an acute);
- an accented letter drawn **without** its accent;
- two glyphs whose code points changed places: the glyph named `softsign-cy` appears when `ъ` is typed.

## Why it matters

It is a wrong letter, not a matter of taste: names, places and prices are misspelled in every document set in the font. Nothing crashes and no program complains, so it is found by a reader.

## How it is checked

1. Letters below U+2000 are taken apart into a base and marks, as Unicode defines them. Within one base, two letters with the same outline are reported.
2. Pairs of accents that a font may draw alike are left out: cedilla and comma below, acute and tonos. When the same two accents look alike over several letters, that is how the font draws them: noted as Harmless.
3. An accented letter with the outline of its base is reported as drawn without the accent. When the font leads the character straight to the plain letter, somebody chose it: a question.
4. The name of every encoded glyph is read by the Adobe Glyph List. If the name means one character and the code another one, and the glyphs of the two changed places, it is a Fix; a single odd name is a question. Names that share a glyph by custom (Δ and ∆, µ and μ, hyphen and soft hyphen) are fine.

## When it does not apply

Letters without a decomposition, ideographs, and fonts without glyph names (for the third part).

## How to fix

Put the right accent into the listed letters. Where the name and the code disagree, look at the drawing first: it tells which of the two is right.

## Example

| Character | Drawing | |
|---|---|---|
| `è` U+00E8 | e with a grave | good |
| `Ǚ` U+01D9 | U with a dieresis only | bad: the caron is missing, the letter reads Ü |
