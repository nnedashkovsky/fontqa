---
id: layout.alternates
title: Figures and small caps are complete in their features
summary: A figure feature has all ten figures, no two of them become one glyph, small caps leave no letter out.
category: D
level: designer
severity: medium
action: fix
applies: Fonts and sources with substitution features.
related: glyphs.tabular, layout.aalt, layout.unreachable
sources:
  - OpenType feature registry, tnum | https://learn.microsoft.com/en-us/typography/opentype/spec/features_pt#tag-tnum
  - OpenType feature registry, onum | https://learn.microsoft.com/en-us/typography/opentype/spec/features_ko#tag-onum
  - OpenType feature registry, smcp | https://learn.microsoft.com/en-us/typography/opentype/spec/features_pt#tag-smcp
---

## What it checks

The lists of substitutions behind the features:

- **figures left out**: `onum` changes nine figures and forgets the 7;
- **two figures become one glyph**: the 3 turns into the old-style 8;
- **letters left out of small caps**: 25 letters change, one does not;
- **an alternate of another character**: `a` gives `b.sc`.

## Why it matters

A feature is a list, typed by hand or made by a script. One name left out, and a price shows one figure of another size. One name taken twice, and a phone number is wrong. With the feature off everything looks right, so the mistake is found by whoever switches it on.

## How it is checked

1. For each figure feature (`tnum onum lnum pnum sups subs sinf numr dnom`) the substitutions of 0–9 are read. Five to nine of ten is a gap. In `tnum` a figure may be missing if it already has the width of the tabular ones; `pnum` may leave figures alone.
2. Two figures that lead to one glyph are always a Fix.
3. In `smcp` and `c2sc`, Latin and Cyrillic alphabets are looked at separately: one to three missing letters of twenty and more is a gap.
4. Names are compared: `three.osf` is an alternate of `three`, `eight.osf` is not. Only names with a suffix that mean one character are compared, and only within one kind (letter with letter, figure with figure).

## When it does not apply

Features with fewer than five figures: superscripts of 1, 2 and 3 only are common.

## How to fix

Correct the list in the feature code. Generated features (Glyphs: *Update* in Font Info > Features) take the glyphs by their suffix, so a missing figure usually means a misspelled name.

## Example

| `onum` | |
|---|---|
| 0–9 → `zero.osf` … `nine.osf` | good |
| 3 → `eight.osf` | bad: 1983 is set as 1988 |
