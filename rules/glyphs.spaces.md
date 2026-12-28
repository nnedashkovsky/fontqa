---
id: glyphs.spaces
title: Space widths
summary: The no-break space is as wide as the space; the space itself is neither wider than an n nor a hair; zero-width characters have width 0; the figure space is as wide as a tabular figure.
category: C
level: designer
severity: medium
action: fix
applies: All fonts that have these characters.
related: glyphs.tabular
sources:
  - Unicode, U+00A0 NO-BREAK SPACE and the space characters | https://www.unicode.org/charts/PDF/U2000.pdf
---

## What it checks

The **word space** (U+0020) should be narrower than the letter n and wider than a fifth of it. Three more kinds of space must have the widths Unicode gives them:

- **No-break space** (U+00A0) — the same width as the normal space (U+0020). It only differs in that a line cannot break at it.
- **Zero-width** characters (U+200B zero-width space, U+200C ZWNJ, U+200D ZWJ, U+2060 word joiner, U+FEFF) — width 0.
- **Figure space** (U+2007) — the width of a tabular digit.

## Why it matters

- A word space of an unusual width is usually a slip of the hand: it tears the text apart, or glues the words together.
- Word processors insert no-break spaces automatically: in French before "?" and "!", between a number and its unit, after short words. If it is wider or narrower than the space, the text gets uneven gaps exactly in those places.
- Zero-width characters are inserted by keyboards and apps to control joining and line breaks. Current browsers and macOS ignore the width the font gives them; an old program may not.
- The figure space is used to align numbers in columns; at the wrong width, columns go out of line.

## How it is checked

1. If both exist, the widths of U+0020 and U+00A0 are compared → **medium** if they differ.
2. Each of U+200B, U+200C, U+200D, U+2060, U+FEFF that exists should have width 0. Otherwise it is **Harmless**: Chromium and macOS give them no width whatever the font says (measured).
3. The word space is compared with the letter n: wider than 1.05 of it or narrower than 0.2 → **Confirm**. Monospaced fonts are left out. In twenty families in use the space is 0.25 to 0.6 of the n.
4. If U+2007 and the digit 0 exist, the figure space is compared with the zero — the zero as the `tnum` feature produces it, if the font has one → **Confirm**, low, if they differ.

## When it does not apply

When the font does not have these characters.

## How to fix

Set the widths in the source. The simplest way for the no-break space: build `nbspace` from `space` as a component, so the two never drift apart.

## Example

| Character | Width | |
|---|---|---|
| space | 230, n is 540 | good |
| nbspace | 230 | good |
| nbspace | 460 | bad: double gaps in French text |
| zero-width joiner | 0 | good |
| figure space | 560 = tabular zero | good |
