---
id: glyphs.tabular
title: Tabular figures are tabular
summary: The figures a tnum feature produces have one width; without the feature, no figure is a few units off the others.
category: C
level: designer
severity: medium
action: fix
applies: Fonts with figures.
related: glyphs.spaces, widths.near_equal
sources:
  - OpenType feature registry, tnum | https://learn.microsoft.com/en-us/typography/opentype/spec/features_pt#tag-tnum
---

## What it checks

The `tnum` feature promises tabular figures: digits of one width, so that numbers line up in columns. The check makes sure the figures it produces really share one width.

Without the feature the plain figures speak for themselves: when seven or more of the ten have one width and the rest are a few units off, they were meant to be equal.

## Why it matters

Tables, price lists, timetables and financial reports rely on tabular figures. If one digit is a few units wider — often "1" or a digit that was redrawn later — the columns drift apart, and the user has no way to fix it in the layout.

## How it is checked

1. In a font with a `tnum` feature, for each digit 0–9 the glyph that `tnum` substitutes is taken (or the digit itself, if `tnum` leaves it unchanged).
2. The widths of these ten glyphs must be equal. The finding lists each glyph with its width.
3. In a font without `tnum`, the most common width of the ten figures is taken. If at least seven share it and the others differ by no more than 30 units of 1000, those are a question.

## When it does not apply

Fonts without the feature whose figures have many widths: they are proportional.

## How to fix

Give all tabular figures the same width — usually the width of the zero. In Glyphs, select the `.tf` figures and set one width for all; check also the tabular variants of other figure sets (old-style tabular, `.tosf`).

## Example

| Glyph | Width | |
|---|---|---|
| zero.tf … nine.tf | 560 | good |
| one.tf | 540 | bad: columns drift by 20 units |
