---
id: layout.anchors
title: Anchors put accents in their place
summary: An accent typed after its letter lands where the ready letter has it and where the other styles put it.
category: D
level: designer
severity: medium
action: fix
applies: Fonts and sources whose feature mark sets accents on letters.
related: layout.marks, glyphs.accents, glyphs.mark_widths
sources:
  - OpenType spec, GPOS mark-to-base attachment | https://learn.microsoft.com/en-us/typography/opentype/spec/gpos#lookup-type-4-subtable-mark-to-base-attachment-positioning
  - Glyphs, Diacritics | https://glyphsapp.com/learn/diacritics
---

## What it checks

Where the anchors of a letter put an accent. [Combining marks are positioned](https://nnedashkovsky.github.io/fontqa/rules/#layout.marks) asks whether there are anchors at all.

## Why it matters

A ready `é` is one glyph. An `e` followed by a combining acute is set by the anchors: that is how stress marks in Russian, tones in many languages and text from some file systems and PDFs arrive. When an anchor was moved or left behind, the accent flies off over one letter only, and the ready letters give no hint of it.

## How it is checked

1. The feature `mark` is read as programs apply it, for the letters of Latin and Cyrillic.
2. **Against the ready letter**: `e` + acute is compared with `é`. When eight or more letters can be compared and 80 % of them agree within 10 thousandths of the em, the ones more than 15 away are reported. Letters whose ready accent has another shape are left out.
3. **Against the family**: in families of three styles or more, the place of a mark above and of one below each letter is compared, in relation to the other letters of the same style. More than 25 away from what two thirds of the styles agree on is reported. Anchors that all move with the weight are a design.
4. From 40 on it is a Fix, below that a question.

The pictures show the letter with the accent where the anchors put it, beside the ready letter or the neighbouring styles.

## When it does not apply

Fonts without the feature `mark`. The caron of `ď ľ ť`, an apostrophe in the ready letter.

## How to fix

Move the anchor of the letter. In Glyphs, select the letters of the style, show anchors and look for the one out of line; `Reset Anchors` gives the usual place.

## Example

| Letter | Accent by its anchors | Ready letter | |
|---|---|---|---|
| `o` | 0 aside, 40 above | 0 aside, 40 above | good |
| `e` | 0 aside, 190 above | 0 aside, 40 above | bad: the acute flies off |
