---
id: glyphs.brackets
title: Paired signs match
summary: ( ), [ ], { }, « », ‹ ›, < > and ≤ ≥ stand at one height and are equally wide.
category: C
level: designer
severity: medium
action: fix
applies: Fonts and sources with both signs of a pair.
related: glyphs.sign_widths, outline.zones
sources:
  - Unicode, Bidi_Mirroring_Glyph: which signs are mirror images | https://www.unicode.org/reports/tr9/#Mirroring
---

## What it checks

The foot, the top and the width of the second sign of a pair against the first.

## Why it matters

The two always meet in one line: `(like this)`. A bracket that closes lower than it opens looks like a mistake in the text, and quotes that jump make a headline restless.

## How it is checked

1. The outlines of both signs are measured, in thousandths of the em.
2. A difference of more than 1.5 in height is reported. From 5 on it is a Fix, below that a question: it may come from rounding.
3. A difference of more than 3.5 in width is a question. In slanted fonts from 8 on: the slant itself makes one of the two a little wider.

No family is needed. No design explains a bracket that is lower than its partner.

## When it does not apply

Curly quotes: `“` and `”` are turned, not mirrored, and may stand at different heights.

## How to fix

Mirror the good one again (Glyphs: Path > Flip Horizontally on a copy, or a component with a scale of −100 %), or set both to one height. Check the `.case` forms too.

## Example

| Pair | Foot and top | |
|---|---|---|
| `( )` | −120 to 760, −120 to 760 | good |
| `( )` | −120 to 760, −129 to 751 | bad: the second one is 9 lower |
