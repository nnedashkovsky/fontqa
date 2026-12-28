---
id: glyphs.sign_widths
title: Signs of arithmetic share one width
summary: When most of + − = × ÷ < > have one width, the others have it too.
category: C
level: designer
severity: low
action: confirm
applies: Fonts and sources with five or more signs of arithmetic, most of them of one width.
related: glyphs.tabular, glyphs.brackets, widths.near_equal
sources:
  - Unicode Technical Report 25, Unicode support for mathematics | https://www.unicode.org/reports/tr25/
---

## What it checks

The advance widths of `+ − = × ÷ < > ± ≠ ≤ ≥ ≈ ¬`.

## Why it matters

Signs of one width let columns of figures line up and formulas sit evenly. Most families draw them all on one width. The one that leaves it was usually edited alone.

## How it is checked

1. When at least five of the signs are there and 70 % of them share a width, the others are compared with it.
2. In a family of three styles or more the sign is reported when no more than a quarter of the styles have it so; then it is a Fix. In one font alone it is a question.

A font whose signs have many widths has decided against one width. It is not reported.

## When it does not apply

Fonts with fewer than five of the signs, and families where the sign has a width of its own in several styles.

## How to fix

Give the sign the width of the others and put the drawing in the middle. In Glyphs a width can be tied to another glyph with a metrics key: `=plus`.

## Example

| Sign | Width | |
|---|---|---|
| `+ − = ÷` | 600 | good |
| `×` | 612 | bad: a column with × is out of line |
