---
id: glyphs.canonical_twins
title: Characters that normalize to another look like it
summary: The Ohm, Angstrom and Kelvin signs, the compatibility ideographs and similar characters are drawn like the character they normalize to.
category: C
level: designer
severity: low
action: confirm
applies: All fonts.
related: glyphs.empty_mapped, glyphs.spaces
sources:
  - Unicode Standard, normalization forms (singleton canonical decompositions) | https://www.unicode.org/reports/tr15/
---

## What it checks

Some characters exist only for compatibility and have a *singleton canonical decomposition*: the Ohm sign U+2126 is the Greek capital omega U+03A9, the Angstrom sign U+212B is Å (U+00C5), the Kelvin sign U+212A is K, and the CJK compatibility ideographs (U+F900–U+FAFF, U+2F800–U+2FA1D) are unified ideographs. Unicode treats each pair as the same character.

## Why it matters

Text that has been normalized (many systems, searches and databases do it) turns the first character into the second, so the reader sees the second one's glyph. A twin that is drawn differently — another outline or another width — shows its own drawing only in text that was not normalized, which is rarely what the designer wants. Reference fonts usually draw the pair identically. Some fonts differ on purpose (a Han compatibility ideograph can be a regional variant), so the check asks for confirmation.

## How it is checked

For every encoded character with a singleton canonical decomposition whose equivalent is also in the font and is not a blank, both glyphs are compared: the advance widths, and the outlines with components decomposed (coordinates within 1 unit). Characters mapped to the same glyph pass. The ones that differ are listed with the reason.

## When it does not apply

Fonts without any such character pass silently.

## How to fix

Make the twin identical to its equivalent: in Glyphs, build the Ohm sign as a component of Omega and the Angstrom sign as a component of Å, with the same width. If the difference is intended (a variant form), confirm it.

## Example

| Character | Equivalent | |
|---|---|---|
| Å U+212B (component of Å) | Å U+00C5 | good |
| Ω U+2126 with a different shape | Ω U+03A9 | confirm: another outline |
